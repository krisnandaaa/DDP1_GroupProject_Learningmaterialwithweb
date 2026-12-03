from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from grade_tracker.services import calculate_user_gpa_overview
from practice.models import PracticeSet


@login_required
def dashboard_index(request):
    profile = getattr(request.user, 'profile', None)
    overview = calculate_user_gpa_overview(request.user)
    practice_sets_count = PracticeSet.objects.filter(user=request.user).count()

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
