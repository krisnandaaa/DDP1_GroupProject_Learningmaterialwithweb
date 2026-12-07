from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.permissions import get_actor_user
from courses.models import UserCourse
from .forms import AssessmentComponentForm, TargetScoreForm
from .models import AssessmentComponent, GradeCourse
from .services import (
    calculate_course_grade,
    calculate_user_gpa_overview,
    clone_scale_for_course,
    ensure_grade_course,
    get_or_create_default_scale,
)


def _build_course_workspace_context(user_course: UserCourse, component_form=None) -> dict:
    grade_course = ensure_grade_course(user_course)
    components = list(grade_course.components.all())
    summary = calculate_course_grade(grade_course, components=components)
    scale = grade_course.grade_scale or get_or_create_default_scale()
    scale_rules = list(scale.rules.order_by('-min_score'))

    chart_data = {
        'labels': [c.name for c in components],
        'scores': [float(c.score) if c.score is not None else None for c in components],
        'weights': [float(c.weight) for c in components],
        'contributions': [
            float(c.weighted_contribution) if c.weighted_contribution is not None else 0.0
            for c in components
        ],
        'earned': float(summary.current_weighted_contribution),
        'remaining_weight': float(summary.remaining_weight),
        'target': float(grade_course.target_score),
    }

    return {
        'user_course': user_course,
        'grade_course': grade_course,
        'components': components,
        'incomplete_components': [c for c in components if c.score is None],
        'summary': summary,
        'scale': scale,
        'scale_rules': scale_rules,
        'target_form': TargetScoreForm(instance=grade_course),
        'component_form': component_form or AssessmentComponentForm(),
        'chart_data': chart_data,
    }


def _get_actor_user_course(request, course_id: int) -> UserCourse:
    actor = get_actor_user(request, create_guest=False)
    if actor is None:
        raise Http404('Course not found.')
    return get_object_or_404(UserCourse, pk=course_id, user=actor)


def _render_workspace_or_redirect(request, user_course: UserCourse, component_form=None):
    ctx = _build_course_workspace_context(user_course, component_form=component_form)
    if request.headers.get('HX-Request'):
        return render(request, 'grade_tracker/partials/workspace.html', ctx)
    return redirect('grade_tracker:course_detail', course_id=user_course.pk)


def grade_tracker_index(request):
    actor = get_actor_user(request, create_guest=False)
    overview = calculate_user_gpa_overview(actor)
    return render(
        request,
        'grade_tracker/index.html',
        {
            'overview': overview,
            'page_title': 'Grade Tracker',
        },
    )


def course_grade_detail(request, course_id: int):
    user_course = _get_actor_user_course(request, course_id)
    ctx = _build_course_workspace_context(user_course)
    ctx['page_title'] = f'{user_course.code} — Grade Tracker'
    return render(request, 'grade_tracker/course_detail.html', ctx)


@require_POST
def update_target_score(request, course_id: int):
    user_course = _get_actor_user_course(request, course_id)
    grade_course = ensure_grade_course(user_course)
    form = TargetScoreForm(request.POST, instance=grade_course)
    if form.is_valid():
        form.save()
        if not request.headers.get('HX-Request'):
            messages.success(request, 'Target grade updated.')
    else:
        messages.error(request, 'Please enter a valid target score between 0 and 100.')
    return _render_workspace_or_redirect(request, user_course)


@require_POST
def add_component(request, course_id: int):
    user_course = _get_actor_user_course(request, course_id)
    grade_course = ensure_grade_course(user_course)
    form = AssessmentComponentForm(request.POST)
    if form.is_valid():
        with transaction.atomic():
            comp = form.save(commit=False)
            comp.grade_course = grade_course
            comp.order = grade_course.components.count() + 1
            comp.save()
        if not request.headers.get('HX-Request'):
            messages.success(request, f'Added assessment "{comp.name}".')
        return _render_workspace_or_redirect(request, user_course)

    if request.headers.get('HX-Request'):
        ctx = _build_course_workspace_context(user_course, component_form=form)
        return render(request, 'grade_tracker/partials/workspace.html', ctx)
    messages.error(request, 'Invalid assessment data. Check weight (0–100) and score (0–100).')
    return redirect('grade_tracker:course_detail', course_id=user_course.pk)


@require_POST
def update_component(request, course_id: int, component_id: int):
    user_course = _get_actor_user_course(request, course_id)
    grade_course = ensure_grade_course(user_course)
    component = get_object_or_404(AssessmentComponent, pk=component_id, grade_course=grade_course)
    form = AssessmentComponentForm(request.POST, instance=component)
    if form.is_valid():
        form.save()
        if not request.headers.get('HX-Request'):
            messages.success(request, f'Updated "{component.name}".')
    else:
        messages.error(request, 'Invalid assessment input. Ensure weights and scores are within 0–100.')
    return _render_workspace_or_redirect(request, user_course)


@require_POST
def delete_component(request, course_id: int, component_id: int):
    user_course = _get_actor_user_course(request, course_id)
    grade_course = ensure_grade_course(user_course)
    component = get_object_or_404(AssessmentComponent, pk=component_id, grade_course=grade_course)
    component.delete()
    if not request.headers.get('HX-Request'):
        messages.success(request, 'Assessment component removed.')
    return _render_workspace_or_redirect(request, user_course)


@require_POST
def what_if_simulate(request, course_id: int):
    user_course = _get_actor_user_course(request, course_id)
    grade_course = ensure_grade_course(user_course)
    components = list(grade_course.components.all())

    hypothetical_scores: dict[int, Decimal] = {}
    for comp in components:
        if comp.score is None:
            raw_val = request.POST.get(f'sim_{comp.pk}', '').strip()
            if raw_val != '':
                try:
                    val = Decimal(raw_val)
                    if Decimal('0') <= val <= Decimal('100'):
                        hypothetical_scores[comp.pk] = val
                except (InvalidOperation, ValueError):
                    pass

    sim_summary = calculate_course_grade(
        grade_course,
        components=components,
        hypothetical_scores=hypothetical_scores,
    )
    return render(
        request,
        'grade_tracker/partials/what_if_result.html',
        {
            'grade_course': grade_course,
            'sim_summary': sim_summary,
            'hypothetical_scores': hypothetical_scores,
        },
    )


@require_POST
def update_course_scale(request, course_id: int):
    user_course = _get_actor_user_course(request, course_id)
    grade_course = ensure_grade_course(user_course)

    if request.POST.get('reset_default') == '1':
        grade_course.grade_scale = get_or_create_default_scale()
        grade_course.save(update_fields=['grade_scale', 'updated_at'])
        messages.success(request, 'Grading scale reset to the default 4.00 scale.')
        return redirect('grade_tracker:course_detail', course_id=user_course.pk)

    letters = request.POST.getlist('letter_grade')
    min_scores = request.POST.getlist('min_score')
    grade_points = request.POST.getlist('grade_point')

    parsed_rules: list[tuple[str, Decimal, Decimal]] = []
    seen_letters = set()
    seen_scores = set()
    try:
        for letter, ms, gp in zip(letters, min_scores, grade_points):
            clean_letter = letter.strip().upper()
            if not clean_letter:
                continue
            score_val = Decimal(ms.strip())
            gp_val = Decimal(gp.strip())
            if not (Decimal('0') <= score_val <= Decimal('100')):
                raise ValueError('Minimum score must be between 0 and 100.')
            if not (Decimal('0') <= gp_val <= Decimal('4')):
                raise ValueError('Grade point must be between 0.00 and 4.00.')
            if clean_letter in seen_letters or score_val in seen_scores:
                raise ValueError('Duplicate letter grades or score thresholds are not allowed.')
            seen_letters.add(clean_letter)
            seen_scores.add(score_val)
            parsed_rules.append((clean_letter, score_val, gp_val))

        if not parsed_rules:
            raise ValueError('At least one grading rule is required.')
    except (InvalidOperation, ValueError) as exc:
        messages.error(request, f'Could not save custom scale: {exc}')
        return redirect('grade_tracker:course_detail', course_id=user_course.pk)

    clone_scale_for_course(grade_course, parsed_rules)
    messages.success(request, f'Saved custom grading scale for {user_course.code}.')
    return redirect('grade_tracker:course_detail', course_id=user_course.pk)
