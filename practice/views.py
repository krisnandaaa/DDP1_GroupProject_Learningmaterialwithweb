from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.permissions import get_actor_user
from courses.models import Course
from question_bank.models import Topic
from .forms import PracticeGeneratorForm
from .models import PracticeSet, PracticeSetItem
from .services import count_eligible_questions, generate_random_practice_set


def _get_actor_practice_set(request, set_id: int, queryset=None) -> PracticeSet:
    actor = get_actor_user(request, create_guest=False)
    if actor is None:
        raise Http404('Practice set not found.')
    qs = queryset if queryset is not None else PracticeSet.objects
    return get_object_or_404(qs, pk=set_id, user=actor)


def practice_generator_view(request):
    initial_course_id = request.GET.get('course')
    initial = {}
    if initial_course_id and initial_course_id.isdigit():
        course_obj = Course.objects.filter(pk=int(initial_course_id), is_active=True).first()
        if course_obj:
            initial['course'] = course_obj

    if request.method == 'POST':
        form = PracticeGeneratorForm(request.POST)
        if form.is_valid():
            try:
                actor = get_actor_user(request, create_guest=True)
                result = generate_random_practice_set(
                    user=actor,
                    course=form.cleaned_data['course'],
                    requested_count=form.cleaned_data['question_count'],
                    exam_types=form.cleaned_data['exam_types'],
                    year=form.cleaned_data.get('year'),
                    topic=form.cleaned_data.get('topic'),
                    difficulty=form.cleaned_data.get('difficulty') or None,
                    question_type=form.cleaned_data.get('question_type') or None,
                    title=form.cleaned_data.get('title', ''),
                )
            except ValidationError as exc:
                form.add_error(None, exc.message)
            else:
                if result.notice:
                    messages.warning(request, result.notice)
                else:
                    messages.success(
                        request,
                        f'Generated practice set "{result.practice_set.title}" with {result.practice_set.actual_count} random questions.',
                    )
                return redirect('practice:detail', set_id=result.practice_set.pk)
    else:
        form = PracticeGeneratorForm(initial=initial, course_id=initial_course_id)

    return render(
        request,
        'practice/generator.html',
        {
            'form': form,
            'page_title': 'Practice Generator',
        },
    )


def course_topics_options(request):
    """HTMX endpoint returning topic <option>s and available question count for selected course."""
    course_id = request.GET.get('course', '').strip()
    selected_topic = request.GET.get('topic', '').strip()
    topics = []
    available_count = None
    if course_id.isdigit():
        course = Course.objects.filter(pk=int(course_id), is_active=True).first()
        if course:
            topics = list(Topic.objects.filter(course=course).order_by('name'))
            available_count = count_eligible_questions(course=course)

    return render(
        request,
        'practice/partials/topic_options.html',
        {
            'topics': topics,
            'selected_topic': selected_topic,
            'available_count': available_count,
        },
    )


def practice_history_view(request):
    actor = get_actor_user(request, create_guest=False)
    practice_sets = (
        PracticeSet.objects.filter(user=actor).select_related('course').order_by('-created_at')
        if actor
        else PracticeSet.objects.none()
    )
    return render(
        request,
        'practice/history.html',
        {
            'practice_sets': practice_sets,
            'page_title': 'Practice History',
        },
    )


def practice_detail_view(request, set_id: int):
    practice_set = _get_actor_practice_set(
        request,
        set_id,
        queryset=PracticeSet.objects.prefetch_related('items__source_question__images'),
    )
    items = list(practice_set.items.all())
    reviewed_count = sum(1 for item in items if item.is_reviewed)
    return render(
        request,
        'practice/detail.html',
        {
            'practice_set': practice_set,
            'items': items,
            'reviewed_count': reviewed_count,
            'page_title': practice_set.title,
        },
    )


@require_POST
def practice_item_update(request, set_id: int, item_id: int):
    practice_set = _get_actor_practice_set(request, set_id)
    item = get_object_or_404(PracticeSetItem, pk=item_id, practice_set=practice_set)

    if 'user_answer' in request.POST:
        item.user_answer = request.POST.get('user_answer', '')
    if request.POST.get('toggle_flag') == '1':
        item.is_flagged = not item.is_flagged
    if request.POST.get('toggle_reviewed') == '1':
        item.is_reviewed = not item.is_reviewed
    item.save()

    if request.headers.get('HX-Request'):
        return render(request, 'practice/partials/practice_item_card.html', {'practice_set': practice_set, 'item': item})
    return redirect('practice:detail', set_id=practice_set.pk)


@require_POST
def practice_toggle_complete(request, set_id: int):
    practice_set = _get_actor_practice_set(request, set_id)
    practice_set.is_completed = not practice_set.is_completed
    practice_set.save(update_fields=['is_completed'])
    return redirect('practice:detail', set_id=practice_set.pk)


@require_POST
def practice_delete(request, set_id: int):
    practice_set = _get_actor_practice_set(request, set_id)
    title = practice_set.title
    practice_set.delete()
    messages.success(request, f'Deleted practice set "{title}" from your history.')
    return redirect('practice:history')
