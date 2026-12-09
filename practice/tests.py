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

    def test_moodle_boilerplate_and_missing_math_holes_cleaned_and_filtered(self):
        from question_bank.services import clean_question_text, format_math_expressions, is_non_question_text

        moodle_junk = (
            'Started on Monday, 9 February 2026, 8:15 AM State Finished Completed on Thursday, 12 February 2026, 7:00 AM '
            'Time taken 2 days 22 hours Grade\n\n100.00 out of 100.00 Home / My courses / PROG. S1 FAK. REGULER / '
            'REG - Genap 2025/2026 / [Reg] Matematika Diskret 2 / Pre-Class Quiz / Pre-Class Quiz 02 '
            'Lengkapi faktorisasi dari bilangan 31941 berikut:\n\n31941 = 3^ 3 7 13 ^2 (Catatan:\n\n^ bermakna ) 2 5 11 '
            'Your answer is correct.'
        )
        cleaned = clean_question_text(moodle_junk)
        self.assertNotIn('Started on', cleaned)
        self.assertNotIn('Home / My courses', cleaned)
        self.assertNotIn('Your answer is correct', cleaned)
        self.assertTrue(is_non_question_text(cleaned))

        math_formatted = format_math_expressions(
            'Untuk a,b, dan m bilangan bulat, serta m > 0, buktikan: "Jika a mod m = b mod m maka berlaku a ≡ b(mod m)"'
        )
        self.assertIn('\\(m > 0\\)', math_formatted)
        self.assertIn('\\(a \\bmod m = b \\bmod m\\)', math_formatted)
        self.assertIn('\\(a \\equiv b \\pmod{m}\\)', math_formatted)

        linalg = format_math_expressions(
            clean_question_text('Diketahui T = T1oT2 dengan T1: R2 \U0001f86aR2, 4x 9, dan T-1 apabila ada')
        )
        self.assertIn('\\(T = T_{1} \\circ T_{2}\\)', linalg)
        self.assertIn('\\(T_1: \\mathbb{R}^{2} \\to \\mathbb{R}^{2}\\)', linalg)
        self.assertIn('\\(4 \\times 9\\)', linalg)
        self.assertIn('\\(T^{-1}\\)', linalg)

        mat_fmt = format_math_expressions('Diberikan matriks 2 1 0 0 2 1 1 1 1 A dengan bT = [3 2 1] dan det(A)')
        self.assertIn('$$A = \\begin{bmatrix} 2 & 1 & 0 \\\\ 0 & 2 & 1 \\\\ 1 & 1 & 1 \\end{bmatrix}$$', mat_fmt)
        self.assertIn('\\(b^{T} = \\begin{bmatrix} 3 & 2 & 1 \\end{bmatrix}\\)', mat_fmt)
        self.assertIn('\\(\\det(A)\\)', mat_fmt)

        calc_fmt = format_math_expressions(
            'x = cos(t); y = ln(sec(t) + tan(t)) - sin(t) ketika 0 < t < π 3 (a) Tentukan dy dx saat t = π 4 (b) Tentukan d2y dx2 dan x= 3t2 + 4'
        )
        self.assertIn('\\(x = \\cos(t)\\)', calc_fmt)
        self.assertIn('\\(0 < t < \\frac{\\pi}{3}\\)', calc_fmt)
        self.assertIn('\\(\\frac{dy}{dx}\\)', calc_fmt)
        self.assertIn('\\(t = \\frac{\\pi}{4}\\)', calc_fmt)
        self.assertIn('\\(\\frac{d^{2}y}{dx^{2}}\\)', calc_fmt)
        self.assertIn('\\(x= 3t^{2} + 4\\)', calc_fmt)
