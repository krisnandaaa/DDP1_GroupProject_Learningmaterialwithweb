from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from courses.models import Course
from question_bank.models import ExamCollection, Question, Topic
from practice.models import PracticeSet
from practice.services import generate_random_practice_set


class PracticeGeneratorAndIsolationTests(TestCase):
    def setUp(self):
        self.student1 = User.objects.create_user(
            username='s1', email='s1@ui.ac.id', password='Password123!'
        )
        self.student2 = User.objects.create_user(
            username='s2', email='s2@ui.ac.id', password='Password123!'
        )
        self.course = Course.objects.create(code='CSGE601012', name='Matematika Diskrit 1')
        self.topic_comb = Topic.objects.create(course=self.course, name='Combinatorics')
        self.topic_graph = Topic.objects.create(course=self.course, name='Graph Theory')

        self.col_pub = ExamCollection.objects.create(
            course=self.course, exam_type='UTS', year=2024, is_published=True
        )
        self.col_draft = ExamCollection.objects.create(
            course=self.course, exam_type='UAS', year=2025, is_published=False
        )

        self.questions = []
        for idx in range(1, 6):
            self.questions.append(
                Question.objects.create(
                    collection=self.col_pub,
                    question_number=idx,
                    topic=self.topic_comb,
                    difficulty='MEDIUM',
                    prompt_text=f'Combinatorics Question {idx}',
                    answer_key=f'Secret Answer {idx}',
                    hide_answer_key=(idx == 1),
                    is_published=True,
                )
            )
        # Unpublished question and unpublished collection question must never be selected
        Question.objects.create(
            collection=self.col_pub,
            question_number=6,
            topic=self.topic_comb,
            prompt_text='Unpublished Q',
            is_published=False,
        )
        Question.objects.create(
            collection=self.col_draft,
            question_number=1,
            topic=self.topic_comb,
            prompt_text='Draft Collection Q',
            is_published=True,
        )
        # Different topic
        Question.objects.create(
            collection=self.col_pub,
            question_number=7,
            topic=self.topic_graph,
            prompt_text='Graph Q',
            is_published=True,
        )

    def test_random_sampling_no_duplicates_and_hidden_answer_protection(self):
        result = generate_random_practice_set(
            user=self.student1,
            course=self.course,
            requested_count=4,
            topic=self.topic_comb,
        )
        self.assertFalse(result.was_truncated)
        self.assertEqual(result.practice_set.actual_count, 4)

        items = list(result.practice_set.items.all())
        source_ids = [item.source_question_id for item in items]
        self.assertEqual(len(source_ids), len(set(source_ids)))  # Zero duplicates

        for item in items:
            self.assertNotIn('Unpublished', item.prompt_snapshot)
            self.assertNotIn('Draft Collection', item.prompt_snapshot)
            if item.source_question_id == self.questions[0].pk:
                self.assertTrue(item.answer_hidden_snapshot)
                self.assertEqual(item.answer_key_snapshot, '')

    def test_insufficient_available_questions_handled_gracefully(self):
        result = generate_random_practice_set(
            user=self.student1,
            course=self.course,
            requested_count=10,
            topic=self.topic_comb,
        )
        self.assertTrue(result.was_truncated)
        self.assertEqual(result.available_count, 5)
        self.assertEqual(result.practice_set.actual_count, 5)
        self.assertIsNotNone(result.notice)

    def test_zero_matching_questions_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            generate_random_practice_set(
                user=self.student1,
                course=self.course,
                requested_count=5,
                year=1999,
            )
        self.assertEqual(PracticeSet.objects.count(), 0)

    def test_practice_set_preserves_snapshot_after_unpublish_and_isolates_users(self):
        result = generate_random_practice_set(
            user=self.student1,
            course=self.course,
            requested_count=2,
            topic=self.topic_comb,
        )
        ps = result.practice_set

        # Unpublish collection afterwards — snapshot must remain intact for student1
        self.col_pub.is_published = False
        self.col_pub.save()

        self.client.force_login(self.student1)
        resp_owner = self.client.get(reverse('practice:detail', args=[ps.pk]))
        self.assertEqual(resp_owner.status_code, 200)
        self.assertContains(resp_owner, 'Combinatorics Question')

        # Another student cannot view or delete student1's practice set
        self.client.force_login(self.student2)
        self.assertEqual(self.client.get(reverse('practice:detail', args=[ps.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('practice:delete', args=[ps.pk])).status_code, 404)
        self.assertTrue(PracticeSet.objects.filter(pk=ps.pk).exists())

    def test_random_practice_excludes_non_question_artifacts_and_renders_latex(self):
        # Inject non-question artifacts into the published collection
        Question.objects.create(
            collection=self.col_pub,
            question_number=99,
            topic=self.topic_comb,
            prompt_text='Nama:_____________ NPM: _____________ PERNYATAAN KESANGGUPAN MENTAATI TATA TERTIB UJIAN',
            is_published=True,
        )
        Question.objects.create(
            collection=self.col_pub,
            question_number=100,
            topic=self.topic_comb,
            prompt_text='Ekivalensi Logika Proposisi . . . . . . . . . . 12',
            is_published=True,
        )
        Question.objects.create(
            collection=self.col_pub,
            question_number=101,
            topic=self.topic_comb,
            prompt_text='Mahasiswa memahami konsep bilangan nyata dan sifat operasi aljabar.',
            is_published=True,
        )
        # Add LaTeX expression to one valid question
        self.questions[1].latex_expression = '\\binom{n}{k} = \\frac{n!}{k!(n-k)!}'
        self.questions[1].save()

        result = generate_random_practice_set(
            user=self.student1,
            course=self.course,
            requested_count=10,
            topic=self.topic_comb,
        )
        self.assertEqual(result.available_count, 5)
        self.assertEqual(result.practice_set.actual_count, 5)
        prompts = [item.prompt_snapshot for item in result.practice_set.items.all()]
        self.assertFalse(any('PERNYATAAN KESANGGUPAN' in p for p in prompts))
        self.assertFalse(any('. . . . . .' in p for p in prompts))
        self.assertFalse(any('Mahasiswa memahami' in p for p in prompts))

        self.client.force_login(self.student1)
        resp = self.client.get(reverse('practice:detail', args=[result.practice_set.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'data-latex-block')
        self.assertContains(resp, 'math-render')
