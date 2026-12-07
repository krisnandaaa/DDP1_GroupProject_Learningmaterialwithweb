from django.contrib import messages
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.permissions import admin_required, get_actor_user
from .forms import GlobalCourseForm, UserCourseForm
from .models import Course, UserCourse


def my_courses_list(request):
    actor = get_actor_user(request, create_guest=False)
    user_courses = (
        UserCourse.objects.filter(user=actor)
        .select_related('global_course')
        .order_by('-is_active', 'semester_order', 'code')
        if actor
        else UserCourse.objects.none()
    )
    global_courses = Course.objects.filter(is_active=True).order_by('code')
    tracked_global_ids = set(
        user_courses.exclude(global_course_id__isnull=True).values_list('global_course_id', flat=True)
    )
    return render(
        request,
        'courses/my_courses.html',
        {
            'user_courses': user_courses,
            'global_courses': global_courses,
            'tracked_global_ids': tracked_global_ids,
            'page_title': 'My Courses',
        },
    )


def user_course_create(request):
    actor = get_actor_user(request, create_guest=(request.method == 'POST'))
    profile = getattr(actor, 'profile', None) if actor else None
    initial = {}
    if profile and profile.current_semester:
        initial['semester'] = profile.current_semester

    global_id = request.GET.get('global_id')
    if global_id:
        g_course = get_object_or_404(Course, pk=global_id, is_active=True)
        initial.update(
            {
                'global_course': g_course.pk,
                'code': g_course.code,
                'name': g_course.name,
                'credits': g_course.default_credits,
            }
        )

    if request.method == 'POST':
        form = UserCourseForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                course = form.save(commit=False)
                course.user = actor
                course.save()
            messages.success(request, f'Added "{course.code} — {course.name}" to your courses.')
            next_url = request.POST.get('next')
            if next_url == 'grade_tracker':
                return redirect('grade_tracker:course_detail', course_id=course.pk)
            return redirect('courses:my_courses')
    else:
        form = UserCourseForm(initial=initial)

    global_courses_meta = {
        str(c.pk): {'code': c.code, 'name': c.name, 'credits': c.default_credits}
        for c in Course.objects.filter(is_active=True)
    }

    return render(
        request,
        'courses/user_course_form.html',
        {
            'form': form,
            'is_edit': False,
            'global_courses_meta': global_courses_meta,
            'page_title': 'Add Course',
        },
    )


def user_course_update(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    if actor is None:
        raise Http404('Course not found.')
    course = get_object_or_404(UserCourse, pk=pk, user=actor)
    if request.method == 'POST':
        form = UserCourseForm(request.POST, instance=course)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, f'Updated "{course.code} — {course.name}".')
            return redirect('courses:my_courses')
    else:
        form = UserCourseForm(instance=course)

    global_courses_meta = {
        str(c.pk): {'code': c.code, 'name': c.name, 'credits': c.default_credits}
        for c in Course.objects.filter(is_active=True)
    }

    return render(
        request,
        'courses/user_course_form.html',
        {
            'form': form,
            'course': course,
            'is_edit': True,
            'global_courses_meta': global_courses_meta,
            'page_title': f'Edit {course.code}',
        },
    )


@require_POST
def user_course_delete(request, pk: int):
    actor = get_actor_user(request, create_guest=False)
    if actor is None:
        raise Http404('Course not found.')
    course = get_object_or_404(UserCourse, pk=pk, user=actor)
    label = f'{course.code} — {course.name}'
    course.delete()
    messages.success(request, f'Removed "{label}" from your tracked courses.')
    return redirect('courses:my_courses')


def global_course_meta(request, pk: int):
    course = get_object_or_404(Course, pk=pk, is_active=True)
    return JsonResponse(
        {
            'id': course.pk,
            'code': course.code,
            'name': course.name,
            'credits': course.default_credits,
        }
    )


@admin_required
def global_course_manage(request):
    courses = Course.objects.all().order_by('code')
    return render(
        request,
        'courses/admin_global_courses.html',
        {
            'courses': courses,
            'page_title': 'Manage Global Courses',
        },
    )


@admin_required
def global_course_create(request):
    if request.method == 'POST':
        form = GlobalCourseForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                course = form.save(commit=False)
                course.created_by = request.user
                course.save()
            messages.success(request, f'Global course "{course.code} — {course.name}" created.')
            return redirect('courses:global_manage')
    else:
        form = GlobalCourseForm()

    return render(
        request,
        'courses/admin_global_course_form.html',
        {'form': form, 'is_edit': False, 'page_title': 'New Global Course'},
    )


@admin_required
def global_course_update(request, pk: int):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        form = GlobalCourseForm(request.POST, instance=course)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, f'Global course "{course.code}" updated.')
            return redirect('courses:global_manage')
    else:
        form = GlobalCourseForm(instance=course)

    return render(
        request,
        'courses/admin_global_course_form.html',
        {'form': form, 'course': course, 'is_edit': True, 'page_title': f'Edit {course.code}'},
    )


@admin_required
@require_POST
def global_course_delete(request, pk: int):
    course = get_object_or_404(Course, pk=pk)
    label = f'{course.code} — {course.name}'
    course.delete()
    messages.success(request, f'Global course "{label}" deleted.')
    return redirect('courses:global_manage')
