from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from courses.models import UserCourse
from grade_tracker.forms import AssessmentComponentForm
from grade_tracker.models import AssessmentComponent
from grade_tracker.services import (
    calculate_course_grade,
    calculate_user_gpa_overview,
    ensure_grade_course,
)


class GradeCalculationEngineTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username='student1',
            email='s1@ui.ac.id',
            password='Password123!',
        )
        self.other_student = User.objects.create_user(
            username='student2',
            email='s2@ui.ac.id',
            password='Password123!',
        )
        self.user_course = UserCourse.objects.create(
            user=self.student,
            code='CSGE601012',
            name='Matematika Diskrit 1',
            credits=3,
            semester='2025/2026 - Odd',
            semester_order=1,
        )
        self.grade_course = ensure_grade_course(self.user_course)
        self.grade_course.target_score = Decimal('85.00')
        self.grade_course.save()

    def test_prompt_example_target_calculation_achievable(self):
        # Quiz: 85 (15%), Assignments: 90 (20%), UTS: 75 (30%), UAS: ungraded (35%)
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='Quiz', weight=Decimal('15'), score=Decimal('85'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='Assignments', weight=Decimal('20'), score=Decimal('90'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('30'), score=Decimal('75'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UAS', weight=Decimal('35'), score=None)

        summary = calculate_course_grade(self.grade_course)
        # 12.75 + 18.00 + 22.50 = 53.25
        self.assertEqual(summary.current_weighted_contribution, Decimal('53.25'))
        self.assertEqual(summary.remaining_weight, Decimal('35.00'))
        self.assertFalse(summary.is_complete)
        self.assertIsNone(summary.final_grade)
        self.assertEqual(summary.target_analysis.status, 'achievable')
        self.assertTrue(summary.target_analysis.achievable)
        # (85 - 53.25) / 0.35 = 90.7142... -> 90.71
        self.assertEqual(summary.target_analysis.required_score, Decimal('90.71'))

    def test_missing_grades_not_treated_as_zero_and_what_if_simulation(self):
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('50'), score=Decimal('80'))
        uas = AssessmentComponent.objects.create(grade_course=self.grade_course, name='UAS', weight=Decimal('50'), score=None)

        summary = calculate_course_grade(self.grade_course)
        self.assertEqual(summary.current_weighted_contribution, Decimal('40.00'))
        self.assertEqual(summary.current_average_on_completed, Decimal('80.00'))

        sim = calculate_course_grade(self.grade_course, hypothetical_scores={uas.pk: Decimal('90')})
        self.assertTrue(sim.is_what_if)
        self.assertTrue(sim.is_complete)
        self.assertEqual(sim.final_grade, Decimal('85.00'))
        self.assertEqual(sim.letter_grade, 'A')

    def test_target_impossible_exceeds_100(self):
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('60'), score=Decimal('50'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UAS', weight=Decimal('40'), score=None)

        summary = calculate_course_grade(self.grade_course)
        # Current: 30, Max possible: 30 + 40 = 70 < 85
        self.assertEqual(summary.target_analysis.status, 'impossible')
        self.assertFalse(summary.target_analysis.achievable)
        self.assertEqual(summary.target_analysis.max_possible_grade, Decimal('70.00'))

    def test_target_already_achieved(self):
        self.grade_course.target_score = Decimal('70.00')
        self.grade_course.save()
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('80'), score=Decimal('90'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UAS', weight=Decimal('20'), score=None)

        summary = calculate_course_grade(self.grade_course)
        self.assertEqual(summary.target_analysis.status, 'already_achieved')
        self.assertTrue(summary.target_analysis.achievable)
        self.assertEqual(summary.target_analysis.required_score, Decimal('0.00'))

    def test_all_completed_and_gpa_calculation(self):
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('50'), score=Decimal('86'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UAS', weight=Decimal('50'), score=Decimal('88'))

        summary = calculate_course_grade(self.grade_course)
        self.assertEqual(summary.target_analysis.status, 'all_completed')
        self.assertTrue(summary.is_complete)
        self.assertEqual(summary.final_grade, Decimal('87.00'))
        self.assertEqual(summary.letter_grade, 'A')
        self.assertEqual(summary.grade_point, Decimal('4.00'))

        overview = calculate_user_gpa_overview(self.student)
        self.assertEqual(overview['overall_gpa'], Decimal('4.00'))
        self.assertEqual(overview['completed_courses_count'], 1)

    def test_no_components_and_zero_remaining_weight_cases(self):
        empty_summary = calculate_course_grade(self.grade_course)
        self.assertEqual(empty_summary.target_analysis.status, 'no_components')

        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('100'), score=Decimal('75'))
        AssessmentComponent.objects.create(grade_course=self.grade_course, name='Bonus', weight=Decimal('0'), score=None)
        zero_rem_summary = calculate_course_grade(self.grade_course)
        self.assertEqual(zero_rem_summary.target_analysis.status, 'zero_remaining_weight')
        self.assertFalse(zero_rem_summary.target_analysis.achievable)

    def test_weight_validation(self):
        form_neg = AssessmentComponentForm(data={'name': 'Quiz', 'weight': '-5', 'score': '80'})
        self.assertFalse(form_neg.is_valid())

        form_over = AssessmentComponentForm(data={'name': 'Quiz', 'weight': '105', 'score': '80'})
        self.assertFalse(form_over.is_valid())

        AssessmentComponent.objects.create(grade_course=self.grade_course, name='UTS', weight=Decimal('40'), score=Decimal('80'))
        summary = calculate_course_grade(self.grade_course)
        self.assertFalse(summary.is_weight_valid)
        self.assertEqual(summary.target_analysis.status, 'invalid_weights')

    def test_user_ownership_isolation_idor(self):
        comp = AssessmentComponent.objects.create(
            grade_course=self.grade_course,
            name='UTS',
            weight=Decimal('50'),
            score=Decimal('80'),
        )
        self.client.force_login(self.other_student)

        resp_detail = self.client.get(reverse('grade_tracker:course_detail', args=[self.user_course.pk]))
        self.assertEqual(resp_detail.status_code, 404)

        resp_add = self.client.post(
            reverse('grade_tracker:add_component', args=[self.user_course.pk]),
            {'name': 'Hacked', 'weight': '50', 'score': '100'},
        )
        self.assertEqual(resp_add.status_code, 404)

        resp_del = self.client.post(
            reverse('grade_tracker:delete_component', args=[self.user_course.pk, comp.pk])
        )
        self.assertEqual(resp_del.status_code, 404)
        self.assertTrue(AssessmentComponent.objects.filter(pk=comp.pk).exists())
