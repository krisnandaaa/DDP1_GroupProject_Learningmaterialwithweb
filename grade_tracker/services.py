from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Optional
from django.db import transaction
from courses.models import UserCourse
from .models import AssessmentComponent, GradeCourse, GradeScale, GradeScaleRule


DEFAULT_SCALE_RULES = [
    ('A', Decimal('85.00'), Decimal('4.00')),
    ('A-', Decimal('80.00'), Decimal('3.70')),
    ('B+', Decimal('75.00'), Decimal('3.30')),
    ('B', Decimal('70.00'), Decimal('3.00')),
    ('B-', Decimal('65.00'), Decimal('2.70')),
    ('C+', Decimal('60.00'), Decimal('2.30')),
    ('C', Decimal('55.00'), Decimal('2.00')),
    ('D', Decimal('40.00'), Decimal('1.00')),
    ('E', Decimal('0.00'), Decimal('0.00')),
]

HUNDRED = Decimal('100.00')
ZERO = Decimal('0.00')


def q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


@transaction.atomic
def get_or_create_default_scale() -> GradeScale:
    """Return the system default grading scale, seeding standard rules if absent."""
    scale = GradeScale.objects.filter(owner__isnull=True, is_default=True).first()
    if scale is None:
        scale = GradeScale.objects.create(
            owner=None,
            name='Standard University Scale (4.00)',
            is_default=True,
        )
    if not scale.rules.exists():
        GradeScaleRule.objects.bulk_create(
            [
                GradeScaleRule(scale=scale, letter_grade=letter, min_score=min_s, grade_point=gp)
                for letter, min_s, gp in DEFAULT_SCALE_RULES
            ]
        )
    return scale


def ensure_grade_course(user_course: UserCourse) -> GradeCourse:
    """Ensure a GradeCourse exists for the given UserCourse."""
    grade_course, created = GradeCourse.objects.get_or_create(
        user_course=user_course,
        defaults={'grade_scale': get_or_create_default_scale()},
    )
    if grade_course.grade_scale is None:
        grade_course.grade_scale = get_or_create_default_scale()
        grade_course.save(update_fields=['grade_scale'])
    return grade_course


def resolve_letter_and_gpa(
    score: Optional[Decimal],
    scale: Optional[GradeScale],
) -> tuple[Optional[str], Optional[Decimal]]:
    """Map a numeric score (0-100) to (letter_grade, grade_point)."""
    if score is None:
        return None, None
    active_scale = scale or get_or_create_default_scale()
    rules = list(active_scale.rules.order_by('-min_score'))
    if not rules:
        rules = [
            GradeScaleRule(letter_grade=l, min_score=m, grade_point=gp)
            for l, m, gp in DEFAULT_SCALE_RULES
        ]
    for rule in rules:
        if score >= rule.min_score:
            return rule.letter_grade, rule.grade_point
    last = rules[-1]
    return last.letter_grade, last.grade_point


@dataclass
class TargetAnalysis:
    status: str  # no_components, invalid_weights, all_completed, zero_remaining_weight, already_achieved, impossible, achievable
    achievable: Optional[bool]
    required_score: Optional[Decimal]
    max_possible_grade: Decimal
    message: str


@dataclass
class CourseGradeSummary:
    total_components: int
    completed_count: int
    incomplete_count: int
    total_weight: Decimal
    completed_weight: Decimal
    remaining_weight: Decimal
    is_weight_valid: bool
    weight_status: str  # empty, under, exact, over
    current_weighted_contribution: Decimal
    current_average_on_completed: Optional[Decimal]
    is_complete: bool
    final_grade: Optional[Decimal]
    display_score: Optional[Decimal]
    letter_grade: Optional[str]
    grade_point: Optional[Decimal]
    max_possible_grade: Decimal
    min_possible_grade: Decimal
    target_letter: Optional[str]
    target_analysis: TargetAnalysis
    is_what_if: bool = False


def calculate_course_grade(
    grade_course: GradeCourse,
    components: Optional[Iterable[AssessmentComponent]] = None,
    hypothetical_scores: Optional[dict[int, Decimal]] = None,
) -> CourseGradeSummary:
    """
    Single source of truth for weighted grades, target score requirements, and what-if simulation.
    """
    comp_list = list(components if components is not None else grade_course.components.all())
    hypothetical_scores = hypothetical_scores or {}

    total_weight = ZERO
    completed_weight = ZERO
    remaining_weight = ZERO
    contribution = ZERO
    completed_count = 0
    incomplete_names: list[str] = []
    used_what_if = False

    for comp in comp_list:
        total_weight += comp.weight
        effective_score = comp.score
        if effective_score is None and comp.pk in hypothetical_scores:
            effective_score = hypothetical_scores[comp.pk]
            used_what_if = True

        if effective_score is not None:
            completed_count += 1
            completed_weight += comp.weight
            contribution += (comp.weight * effective_score) / HUNDRED
        else:
            remaining_weight += comp.weight
            incomplete_names.append(comp.name)

    total_weight = q2(total_weight)
    completed_weight = q2(completed_weight)
    remaining_weight = q2(remaining_weight)
    contribution = q2(contribution)
    incomplete_count = len(comp_list) - completed_count

    if len(comp_list) == 0:
        weight_status = 'empty'
    elif total_weight < HUNDRED:
        weight_status = 'under'
    elif total_weight > HUNDRED:
        weight_status = 'over'
    else:
        weight_status = 'exact'

    is_weight_valid = total_weight == HUNDRED
    is_complete = is_weight_valid and len(comp_list) > 0 and incomplete_count == 0

    current_avg = None
    if completed_weight > ZERO:
        current_avg = q2((contribution / completed_weight) * HUNDRED)

    final_grade = contribution if is_complete else None
    display_score = final_grade if final_grade is not None else current_avg

    score_for_letter = final_grade if final_grade is not None else display_score
    letter_grade, grade_point = resolve_letter_and_gpa(score_for_letter, grade_course.grade_scale)
    target_letter, _ = resolve_letter_and_gpa(grade_course.target_score, grade_course.grade_scale)

    max_possible = q2(min(HUNDRED, contribution + remaining_weight))
    min_possible = contribution

    target_analysis = _analyze_target(
        target_score=q2(grade_course.target_score),
        target_letter=target_letter,
        total_components=len(comp_list),
        total_weight=total_weight,
        is_weight_valid=is_weight_valid,
        contribution=contribution,
        remaining_weight=remaining_weight,
        incomplete_names=incomplete_names,
        max_possible=max_possible,
    )

    return CourseGradeSummary(
        total_components=len(comp_list),
        completed_count=completed_count,
        incomplete_count=incomplete_count,
        total_weight=total_weight,
        completed_weight=completed_weight,
        remaining_weight=remaining_weight,
        is_weight_valid=is_weight_valid,
        weight_status=weight_status,
        current_weighted_contribution=contribution,
        current_average_on_completed=current_avg,
        is_complete=is_complete,
        final_grade=final_grade,
        display_score=display_score,
        letter_grade=letter_grade,
        grade_point=grade_point,
        max_possible_grade=max_possible,
        min_possible_grade=min_possible,
        target_letter=target_letter,
        target_analysis=target_analysis,
        is_what_if=used_what_if,
    )


def _analyze_target(
    *,
    target_score: Decimal,
    target_letter: Optional[str],
    total_components: int,
    total_weight: Decimal,
    is_weight_valid: bool,
    contribution: Decimal,
    remaining_weight: Decimal,
    incomplete_names: list[str],
    max_possible: Decimal,
) -> TargetAnalysis:
    letter_suffix = f' ({target_letter})' if target_letter else ''

    if total_components == 0:
        return TargetAnalysis(
            status='no_components',
            achievable=None,
            required_score=None,
            max_possible_grade=ZERO,
            message='No assessment components have been entered yet. Add weighted assessments totaling 100% to calculate required scores.',
        )

    if not is_weight_valid:
        diff = q2(abs(HUNDRED - total_weight))
        direction = f'{diff}% short of 100%' if total_weight < HUNDRED else f'{diff}% over 100%'
        return TargetAnalysis(
            status='invalid_weights',
            achievable=None,
            required_score=None,
            max_possible_grade=max_possible,
            message=f'Total assessment weight is {total_weight}% ({direction}). Adjust weights to equal 100% before computing your target.',
        )

    if len(incomplete_names) == 0:
        met = contribution >= target_score
        if met:
            msg = f'All assessments are completed. Your final grade is {contribution:.2f}, achieving your target of {target_score:.2f}{letter_suffix}.'
        else:
            msg = f'All assessments are completed. Your final grade is {contribution:.2f}, which is below your target of {target_score:.2f}{letter_suffix}.'
        return TargetAnalysis(
            status='all_completed',
            achievable=met,
            required_score=None,
            max_possible_grade=contribution,
            message=msg,
        )

    if remaining_weight <= ZERO:
        met = contribution >= target_score
        if met:
            msg = f'Your target of {target_score:.2f}{letter_suffix} is already achieved ({contribution:.2f}); remaining ungraded items carry 0% weight.'
        else:
            msg = f'Remaining ungraded assessments carry 0% weight. Your maximum possible final grade is {contribution:.2f}.'
        return TargetAnalysis(
            status='zero_remaining_weight',
            achievable=met,
            required_score=None,
            max_possible_grade=contribution,
            message=msg,
        )

    if contribution >= target_score:
        return TargetAnalysis(
            status='already_achieved',
            achievable=True,
            required_score=ZERO,
            max_possible_grade=max_possible,
            message=f'Target already achieved! Your current weighted contribution ({contribution:.2f}) already reaches {target_score:.2f}{letter_suffix}.',
        )

    raw_required = (target_score - contribution) / (remaining_weight / HUNDRED)
    required_score = q2(raw_required)

    if required_score > HUNDRED:
        return TargetAnalysis(
            status='impossible',
            achievable=False,
            required_score=required_score,
            max_possible_grade=max_possible,
            message=f'Your target is currently unreachable with the remaining assessment weight. Your maximum possible final grade is {max_possible:.2f}.',
        )

    if len(incomplete_names) == 1:
        target_label = f'your {incomplete_names[0]}'
    else:
        target_label = f'your remaining assessments ({", ".join(incomplete_names)})'

    return TargetAnalysis(
        status='achievable',
        achievable=True,
        required_score=required_score,
        max_possible_grade=max_possible,
        message=f'You need at least {required_score:.2f} on {target_label} to achieve your target grade of {target_score:.2f}{letter_suffix}.',
    )


@transaction.atomic
def clone_scale_for_course(grade_course: GradeCourse, rules_data: list[tuple[str, Decimal, Decimal]]) -> GradeScale:
    """Create or update a course-specific custom grading scale without altering shared scales."""
    scale_name = f'Custom: {grade_course.user_course.code}'
    current_scale = grade_course.grade_scale
    if current_scale and current_scale.owner_id == grade_course.user_course.user_id and current_scale.name == scale_name:
        scale = current_scale
        scale.rules.all().delete()
    else:
        scale = GradeScale.objects.create(
            owner=grade_course.user_course.user,
            name=scale_name,
            is_default=False,
        )
    GradeScaleRule.objects.bulk_create(
        [
            GradeScaleRule(scale=scale, letter_grade=letter, min_score=min_s, grade_point=gp)
            for letter, min_s, gp in rules_data
        ]
    )
    grade_course.grade_scale = scale
    grade_course.save(update_fields=['grade_scale', 'updated_at'])
    return scale


def calculate_user_gpa_overview(user) -> dict:
    """Calculate overall GPA and semester-by-semester GPA trends from completed credit courses."""
    if user is None:
        return {
            'overall_gpa': None,
            'completed_courses_count': 0,
            'total_credits_completed': 0,
            'trend_labels': [],
            'trend_gpas': [],
            'course_rows': [],
        }

    user_courses = (
        UserCourse.objects.filter(user=user)
        .select_related('grade_course__grade_scale')
        .prefetch_related('grade_course__components', 'grade_course__grade_scale__rules')
        .order_by('semester_order', 'code')
    )

    total_quality_points = ZERO
    total_credits = 0
    completed_courses_count = 0
    semester_buckets: dict[tuple[int, str], dict] = {}
    course_rows = []

    for uc in user_courses:
        gc = ensure_grade_course(uc)
        summary = calculate_course_grade(gc)
        course_rows.append((uc, gc, summary))

        if summary.is_complete:
            completed_courses_count += 1
            if uc.credits > 0 and summary.grade_point is not None:
                qp = summary.grade_point * Decimal(uc.credits)
                total_quality_points += qp
                total_credits += uc.credits
                key = (uc.semester_order, uc.semester)
                bucket = semester_buckets.setdefault(key, {'qp': ZERO, 'credits': 0})
                bucket['qp'] += qp
                bucket['credits'] += uc.credits

    overall_gpa = q2(total_quality_points / Decimal(total_credits)) if total_credits > 0 else None

    trend_labels = []
    trend_gpas = []
    for (_, sem_label), bucket in sorted(semester_buckets.items(), key=lambda x: x[0][0]):
        if bucket['credits'] > 0:
            trend_labels.append(sem_label)
            trend_gpas.append(float(q2(bucket['qp'] / Decimal(bucket['credits']))))

    return {
        'overall_gpa': overall_gpa,
        'completed_courses_count': completed_courses_count,
        'total_credits_completed': total_credits,
        'trend_labels': trend_labels,
        'trend_gpas': trend_gpas,
        'course_rows': course_rows,
    }
