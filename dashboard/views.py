from django.shortcuts import render
from accounts.permissions import get_actor_user
from competitions.models import TeamRoom
from courses.models import Course
from grade_tracker.services import calculate_user_gpa_overview
from practice.models import PracticeSet
from question_bank.models import Question


def dashboard_index(request):
    actor = get_actor_user(request, create_guest=False)
    profile = getattr(actor, 'profile', None) if actor else None
    overview = calculate_user_gpa_overview(actor)
    practice_sets_count = PracticeSet.objects.filter(user=actor).count() if actor else 0

    public_courses_count = Course.objects.filter(is_active=True).count()
    public_questions_count = Question.objects.filter(
        is_published=True,
        collection__is_published=True,
        collection__course__is_active=True,
    ).count()
    open_rooms_count = TeamRoom.objects.filter(status=TeamRoom.STATUS_OPEN).count()

    course_rows = overview['course_rows']
    active_rows = [(uc, gc, calc) for uc, gc, calc in course_rows if uc.is_active]

    course_summaries = []
    upcoming_targets = []
    chart_labels = []
    chart_scores = []
    chart_targets = []

    for uc, gc, calc in active_rows:
        progress_pct = min(100, int(round(float(calc.completed_weight))))
        item = {
            'course': uc,
            'grade_course': gc,
            'calc': calc,
            'progress_pct': progress_pct,
        }
        course_summaries.append(item)

        chart_labels.append(uc.code)
        chart_scores.append(float(calc.display_score) if calc.display_score is not None else 0.0)
        chart_targets.append(float(gc.target_score))

        target_met = calc.target_analysis.status in ('already_achieved', 'all_completed') and bool(
            calc.target_analysis.achievable
        )
        if not target_met:
            upcoming_targets.append(item)

    return render(
        request,
        'dashboard/index.html',
        {
            'profile': profile,
            'active_courses_count': len(active_rows),
            'completed_courses_count': overview['completed_courses_count'],
            'overall_gpa': overview['overall_gpa'],
            'practice_sets_count': practice_sets_count,
            'public_courses_count': public_courses_count,
            'public_questions_count': public_questions_count,
            'open_rooms_count': open_rooms_count,
            'course_summaries': course_summaries,
            'upcoming_targets': upcoming_targets,
            'grade_chart_data': {
                'labels': chart_labels,
                'scores': chart_scores,
                'targets': chart_targets,
            },
            'gpa_trend_data': {
                'labels': overview['trend_labels'],
                'gpas': overview['trend_gpas'],
            },
            'page_title': 'Dashboard',
        },
    )
