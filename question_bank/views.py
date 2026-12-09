from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.permissions import admin_required, is_admin_user
from courses.models import Course
from .forms import ExamCollectionForm, ExamPDFUploadForm, QuestionForm
from .models import (
    ExamCollection,
    PDFExtractionDraft,
    Question,
    QuestionImage,
    QuestionOption,
    Topic,
)
from .services import is_valid_question_text, validate_and_extract_pdf


# ---------------------------------------------------------------------------
# Student-Facing Question Bank Views
# ---------------------------------------------------------------------------

def question_bank_index(request):
    if request.GET.get('admin_mode') == '1' and is_admin_user(request.user):
        return redirect('question_bank:admin_manage')

    courses = (
        Course.objects.filter(is_active=True)
        .annotate(
            published_collections_count=Count(
                'exam_collections',
                filter=Q(exam_collections__is_published=True),
                distinct=True,
            ),
            published_questions_count=Count(
                'exam_collections__questions',
                filter=Q(
                    exam_collections__is_published=True,
                    exam_collections__questions__is_published=True,
                ),
                distinct=True,
            ),
        )
        .order_by('code')
    )
    return render(
        request,
        'question_bank/index.html',
        {
            'courses': courses,
            'page_title': 'Question Bank',
        },
    )


def course_question_bank(request, course_id: int):
    course = get_object_or_404(Course, pk=course_id, is_active=True)
    collections = (
        ExamCollection.objects.filter(course=course, is_published=True)
        .annotate(
            published_question_count=Count(
                'questions',
                filter=Q(questions__is_published=True),
            )
        )
        .filter(published_question_count__gt=0)
        .order_by('-year', 'exam_type')
    )
    topics = Topic.objects.filter(course=course).order_by('name')
    years = list(
        collections.values_list('year', flat=True).distinct().order_by('-year')
    )

    questions = (
        Question.objects.filter(
            collection__course=course,
            collection__is_published=True,
            is_published=True,
        )
        .select_related('collection', 'topic')
        .prefetch_related('options', 'images')
        .order_by('-collection__year', 'collection__exam_type', 'question_number', 'id')
    )

    exam_type = request.GET.get('exam_type', '').strip()
    year = request.GET.get('year', '').strip()
    semester = request.GET.get('semester', '').strip()
    topic_id = request.GET.get('topic', '').strip()
    difficulty = request.GET.get('difficulty', '').strip()
    question_type = request.GET.get('question_type', '').strip()
    collection_id = request.GET.get('collection', '').strip()
    search_query = request.GET.get('q', '').strip()

    if exam_type:
        questions = questions.filter(collection__exam_type=exam_type)
    if year.isdigit():
        questions = questions.filter(collection__year=int(year))
    if semester:
        questions = questions.filter(collection__semester=semester)
    if topic_id.isdigit():
        questions = questions.filter(topic_id=int(topic_id))
    if difficulty:
        questions = questions.filter(difficulty=difficulty)
    if question_type:
        questions = questions.filter(question_type=question_type)
    if collection_id.isdigit():
        questions = questions.filter(collection_id=int(collection_id))
    if search_query:
        questions = questions.filter(
            Q(prompt_text__icontains=search_query)
            | Q(topic__name__icontains=search_query)
            | Q(collection__title__icontains=search_query)
        )

    clean_questions = [
        q for q in questions
        if is_valid_question_text(
            q.prompt_text,
            collection_title=q.collection.title,
            options=list(q.options.all()),
        )
    ]

    ctx = {
        'course': course,
        'collections': collections,
        'topics': topics,
        'years': years,
        'questions': clean_questions,
        'exam_type_choices': ExamCollection.EXAM_TYPE_CHOICES,
        'semester_choices': ExamCollection.SEMESTER_CHOICES,
        'difficulty_choices': Question.DIFFICULTY_CHOICES,
        'question_type_choices': Question.QUESTION_TYPE_CHOICES,
        'filters': {
            'exam_type': exam_type,
            'year': year,
            'semester': semester,
            'topic': topic_id,
            'difficulty': difficulty,
            'question_type': question_type,
            'collection': collection_id,
            'q': search_query,
        },
        'page_title': f'{course.code} — Question Bank',
    }

    if request.headers.get('HX-Request'):
        return render(request, 'question_bank/partials/question_list.html', ctx)
    return render(request, 'question_bank/course_detail.html', ctx)


def question_detail(request, question_id: int):
    qs = Question.objects.select_related('collection__course', 'topic').prefetch_related('options', 'images')
    if is_admin_user(request.user):
        question = get_object_or_404(qs, pk=question_id)
    else:
        question = get_object_or_404(
            qs,
            pk=question_id,
            is_published=True,
            collection__is_published=True,
            collection__course__is_active=True,
        )

    can_view_answer = is_admin_user(request.user) or not question.hide_answer_key
    return render(
        request,
        'question_bank/question_detail.html',
        {
            'question': question,
            'course': question.collection.course,
            'can_view_answer': can_view_answer,
            'page_title': f'{question.collection.course.code} • Q{question.question_number}',
        },
    )


# ---------------------------------------------------------------------------
# Administrator-Only Question Bank & PDF Management Views
# ---------------------------------------------------------------------------

@admin_required
def admin_manage_bank(request):
    collections = (
        ExamCollection.objects.select_related('course', 'uploaded_by')
        .annotate(question_count=Count('questions'))
        .order_by('-created_at')
    )
    pending_drafts = (
        PDFExtractionDraft.objects.filter(status=PDFExtractionDraft.STATUS_PENDING)
        .select_related('collection__course')
        .order_by('-created_at')
    )
    return render(
        request,
        'question_bank/admin/manage.html',
        {
            'collections': collections,
            'pending_drafts': pending_drafts,
            'page_title': 'Question Bank Management',
        },
    )


@admin_required
def admin_upload_pdf(request):
    if request.method == 'POST':
        form = ExamPDFUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.cleaned_data['pdf_file']
            try:
                extracted = validate_and_extract_pdf(uploaded_file)
            except ValidationError as exc:
                form.add_error('pdf_file', exc.message)
            else:
                with transaction.atomic():
                    collection = ExamCollection.objects.create(
                        course=form.cleaned_data['course'],
                        exam_type=form.cleaned_data['exam_type'],
                        year=form.cleaned_data['year'],
                        semester=form.cleaned_data['semester'],
                        title=form.cleaned_data['title'],
                        is_published=False,  # Never auto-publish unreviewed uploads
                        source_pdf=uploaded_file,
                        uploaded_by=request.user,
                    )
                    draft = PDFExtractionDraft.objects.create(
                        collection=collection,
                        raw_text=extracted.raw_text,
                        extracted_items=extracted.questions,
                        page_count=extracted.page_count,
                        status=PDFExtractionDraft.STATUS_PENDING,
                        created_by=request.user,
                    )
                messages.success(
                    request,
                    f'Extracted {len(extracted.questions)} candidate question(s) from {extracted.page_count} page(s). Review before publishing.',
                )
                return redirect('question_bank:admin_review_draft', draft_id=draft.pk)
    else:
        form = ExamPDFUploadForm()

    return render(
        request,
        'question_bank/admin/upload_pdf.html',
        {
            'form': form,
            'page_title': 'Upload Examination PDF',
        },
    )


@admin_required
def admin_review_draft(request, draft_id: int):
    draft = get_object_or_404(
        PDFExtractionDraft.objects.select_related('collection__course'),
        pk=draft_id,
    )
    collection = draft.collection
    topics = Topic.objects.filter(course=collection.course).order_by('name')

    if request.method == 'POST':
        action = request.POST.get('action', 'confirm')
        if action == 'discard':
            draft.status = PDFExtractionDraft.STATUS_DISCARDED
            draft.save(update_fields=['status', 'updated_at'])
            messages.info(request, 'Extraction draft discarded. You can still add questions manually.')
            return redirect('question_bank:admin_collection_detail', collection_id=collection.pk)

        item_count = int(request.POST.get('item_count', 0) or 0)
        publish_immediately = request.POST.get('publish_now') == '1'

        created_count = 0
        with transaction.atomic():
            for idx in range(item_count):
                if request.POST.get(f'include_{idx}') != '1':
                    continue
                prompt = request.POST.get(f'prompt_{idx}', '').strip()
                if not prompt:
                    continue

                q_num_raw = request.POST.get(f'number_{idx}', str(idx + 1)).strip()
                q_num = int(q_num_raw) if q_num_raw.isdigit() else (created_count + 1)
                q_type = request.POST.get(f'type_{idx}', Question.TYPE_ESSAY)
                if q_type not in dict(Question.QUESTION_TYPE_CHOICES):
                    q_type = Question.TYPE_ESSAY
                difficulty = request.POST.get(f'difficulty_{idx}', Question.DIFF_MEDIUM)
                if difficulty not in dict(Question.DIFFICULTY_CHOICES):
                    difficulty = Question.DIFF_MEDIUM

                topic_obj = None
                new_topic = request.POST.get(f'new_topic_{idx}', '').strip()
                topic_id = request.POST.get(f'topic_{idx}', '').strip()
                if new_topic:
                    topic_obj, _ = Topic.objects.get_or_create(course=collection.course, name=new_topic)
                elif topic_id.isdigit():
                    topic_obj = Topic.objects.filter(pk=int(topic_id), course=collection.course).first()

                answer_key = request.POST.get(f'answer_{idx}', '').strip()
                latex_expr = request.POST.get(f'latex_{idx}', '').strip()
                hide_answer = request.POST.get(f'hide_answer_{idx}') == '1'

                question = Question.objects.create(
                    collection=collection,
                    question_number=q_num,
                    topic=topic_obj,
                    difficulty=difficulty,
                    question_type=q_type,
                    prompt_text=prompt,
                    latex_expression=latex_expr,
                    answer_key=answer_key,
                    hide_answer_key=hide_answer,
                    is_published=publish_immediately,
                    created_by=request.user,
                )

                # Save optional MCQ options lines ("A. text")
                options_raw = request.POST.get(f'options_{idx}', '').strip()
                if q_type == Question.TYPE_MCQ and options_raw:
                    for opt_idx, line in enumerate(options_raw.splitlines()):
                        clean_line = line.strip()
                        if not clean_line:
                            continue
                        if len(clean_line) > 2 and clean_line[1] in ('.', ')'):
                            label = clean_line[0].upper()
                            opt_text = clean_line[2:].strip()
                        else:
                            label = chr(65 + min(opt_idx, 25))
                            opt_text = clean_line
                        if opt_text:
                            QuestionOption.objects.create(
                                question=question,
                                label=label,
                                text=opt_text,
                                is_correct=(label == answer_key.strip().upper()),
                            )

                created_count += 1

            if publish_immediately and created_count > 0:
                collection.is_published = True
                collection.save(update_fields=['is_published', 'updated_at'])

            draft.status = PDFExtractionDraft.STATUS_CONFIRMED
            draft.save(update_fields=['status', 'updated_at'])

        messages.success(
            request,
            f'Saved {created_count} reviewed question(s) to {collection.title}.',
        )
        return redirect('question_bank:admin_collection_detail', collection_id=collection.pk)

    prepared_items = []
    for item in draft.extracted_items:
        opts = item.get('options') or []
        options_text = '\n'.join(f"{o.get('label', '')}. {o.get('text', '')}" for o in opts)
        prepared_items.append(
            {
                'number': item.get('number', 1),
                'prompt': item.get('prompt', ''),
                'question_type': item.get('question_type', Question.TYPE_ESSAY),
                'difficulty': item.get('difficulty', Question.DIFF_MEDIUM),
                'answer_key': item.get('answer_key', ''),
                'latex_expression': item.get('latex_expression', ''),
                'options_text': options_text,
            }
        )

    return render(
        request,
        'question_bank/admin/review_draft.html',
        {
            'draft': draft,
            'collection': collection,
            'items': prepared_items,
            'topics': topics,
            'question_type_choices': Question.QUESTION_TYPE_CHOICES,
            'difficulty_choices': Question.DIFFICULTY_CHOICES,
            'page_title': f'Review Extracted Questions — {collection.title}',
        },
    )


@admin_required
def admin_collection_create(request):
    if request.method == 'POST':
        form = ExamCollectionForm(request.POST)
        if form.is_valid():
            collection = form.save(commit=False)
            collection.uploaded_by = request.user
            collection.save()
            messages.success(request, f'Created collection "{collection.title}".')
            return redirect('question_bank:admin_collection_detail', collection_id=collection.pk)
    else:
        form = ExamCollectionForm()

    return render(
        request,
        'question_bank/admin/collection_form.html',
        {'form': form, 'page_title': 'New Exam Collection'},
    )


@admin_required
def admin_collection_detail(request, collection_id: int):
    collection = get_object_or_404(
        ExamCollection.objects.select_related('course'),
        pk=collection_id,
    )
    questions = (
        collection.questions.select_related('topic')
        .prefetch_related('options', 'images')
        .order_by('question_number', 'id')
    )
    return render(
        request,
        'question_bank/admin/collection_detail.html',
        {
            'collection': collection,
            'questions': questions,
            'page_title': f'Manage: {collection.title}',
        },
    )


@admin_required
@require_POST
def admin_collection_toggle_publish(request, collection_id: int):
    collection = get_object_or_404(ExamCollection, pk=collection_id)
    collection.is_published = not collection.is_published
    collection.save(update_fields=['is_published', 'updated_at'])
    state = 'published' if collection.is_published else 'unpublished'
    messages.success(request, f'Collection "{collection.title}" is now {state}.')
    return redirect('question_bank:admin_collection_detail', collection_id=collection.pk)


@admin_required
@require_POST
def admin_collection_delete(request, collection_id: int):
    collection = get_object_or_404(ExamCollection, pk=collection_id)
    title = collection.title
    collection.delete()
    messages.success(request, f'Deleted collection "{title}".')
    return redirect('question_bank:admin_manage')


@admin_required
def admin_question_create(request, collection_id: int):
    collection = get_object_or_404(ExamCollection.objects.select_related('course'), pk=collection_id)
    next_number = (collection.questions.count() or 0) + 1

    if request.method == 'POST':
        form = QuestionForm(request.POST, request.FILES, course=collection.course)
        if form.is_valid():
            with transaction.atomic():
                question = form.save(commit=False)
                question.collection = collection
                question.created_by = request.user
                question.save()
                _save_mcq_options_from_post(question, request.POST.get('mcq_options_raw', ''))
                img = form.cleaned_data.get('image_upload')
                if img:
                    QuestionImage.objects.create(question=question, image=img)
            messages.success(request, f'Question #{question.question_number} created.')
            return redirect('question_bank:admin_collection_detail', collection_id=collection.pk)
    else:
        form = QuestionForm(
            course=collection.course,
            initial={'question_number': next_number, 'is_published': collection.is_published},
        )

    return render(
        request,
        'question_bank/admin/question_form.html',
        {
            'form': form,
            'collection': collection,
            'is_edit': False,
            'mcq_options_raw': '',
            'page_title': f'Add Question — {collection.title}',
        },
    )


@admin_required
def admin_question_edit(request, question_id: int):
    question = get_object_or_404(
        Question.objects.select_related('collection__course').prefetch_related('options', 'images'),
        pk=question_id,
    )
    collection = question.collection

    if request.method == 'POST':
        form = QuestionForm(request.POST, request.FILES, instance=question, course=collection.course)
        if form.is_valid():
            with transaction.atomic():
                question = form.save()
                if question.question_type == Question.TYPE_MCQ:
                    _save_mcq_options_from_post(question, request.POST.get('mcq_options_raw', ''), replace=True)
                img = form.cleaned_data.get('image_upload')
                if img:
                    QuestionImage.objects.create(question=question, image=img)
            messages.success(request, f'Question #{question.question_number} updated.')
            return redirect('question_bank:admin_collection_detail', collection_id=collection.pk)
    else:
        form = QuestionForm(instance=question, course=collection.course)

    mcq_options_raw = '\n'.join(f'{o.label}. {o.text}' for o in question.options.all())
    return render(
        request,
        'question_bank/admin/question_form.html',
        {
            'form': form,
            'question': question,
            'collection': collection,
            'is_edit': True,
            'mcq_options_raw': mcq_options_raw,
            'page_title': f'Edit Question #{question.question_number}',
        },
    )


@admin_required
@require_POST
def admin_question_toggle_publish(request, question_id: int):
    question = get_object_or_404(Question, pk=question_id)
    question.is_published = not question.is_published
    question.save(update_fields=['is_published', 'updated_at'])
    return redirect('question_bank:admin_collection_detail', collection_id=question.collection_id)


@admin_required
@require_POST
def admin_question_delete(request, question_id: int):
    question = get_object_or_404(Question, pk=question_id)
    collection_id = question.collection_id
    question.delete()
    messages.success(request, 'Question deleted.')
    return redirect('question_bank:admin_collection_detail', collection_id=collection_id)


def _save_mcq_options_from_post(question: Question, raw_text: str, replace: bool = False) -> None:
    if replace:
        question.options.all().delete()
    if question.question_type != Question.TYPE_MCQ or not raw_text.strip():
        return
    answer_norm = question.answer_key.strip().upper()
    for idx, line in enumerate(raw_text.splitlines()):
        clean = line.strip()
        if not clean:
            continue
        if len(clean) > 2 and clean[1] in ('.', ')'):
            label = clean[0].upper()
            text = clean[2:].strip()
        else:
            label = chr(65 + min(idx, 25))
            text = clean
        if text:
            QuestionOption.objects.create(
                question=question,
                label=label,
                text=text,
                is_correct=(label == answer_norm),
            )
