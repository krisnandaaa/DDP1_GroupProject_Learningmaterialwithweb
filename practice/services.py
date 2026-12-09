from dataclasses import dataclass
import random
from typing import Optional
from django.core.exceptions import ValidationError
from django.db import transaction
from courses.models import Course
from question_bank.models import Question, Topic
from question_bank.services import clean_question_text, is_valid_question_text
from .models import PracticeSet, PracticeSetItem


@dataclass
class PracticeGenerationResult:
    practice_set: PracticeSet
    was_truncated: bool
    available_count: int
    notice: Optional[str]


def get_eligible_questions_queryset(
    *,
    course: Course,
    exam_types: Optional[list[str]] = None,
    year: Optional[int] = None,
    topic: Optional[Topic] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
):
    qs = Question.objects.filter(
        is_published=True,
        collection__is_published=True,
        collection__course=course,
        collection__course__is_active=True,
    )
    if exam_types:
        qs = qs.filter(collection__exam_type__in=exam_types)
    if year is not None:
        qs = qs.filter(collection__year=year)
    if topic is not None:
        qs = qs.filter(topic=topic)
    if difficulty:
        qs = qs.filter(difficulty=difficulty)
    if question_type:
        qs = qs.filter(question_type=question_type)
    return qs


def count_eligible_questions(
    *,
    course: Course,
    exam_types: Optional[list[str]] = None,
    year: Optional[int] = None,
    topic: Optional[Topic] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
) -> int:
    qs = get_eligible_questions_queryset(
        course=course,
        exam_types=exam_types,
        year=year,
        topic=topic,
        difficulty=difficulty,
        question_type=question_type,
    ).select_related('collection').prefetch_related('options')
    return sum(
        1
        for q in qs
        if is_valid_question_text(
            q.prompt_text,
            collection_title=q.collection.title,
            options=list(q.options.all()),
        )
    )


@transaction.atomic
def generate_random_practice_set(
    *,
    user,
    course: Course,
    requested_count: int,
    exam_types: Optional[list[str]] = None,
    year: Optional[int] = None,
    topic: Optional[Topic] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    title: str = '',
) -> PracticeGenerationResult:
    """
    Filter eligible published questions, perform unbiased random sampling without duplicates,
    and persist a PracticeSet with immutable question snapshots.
    """
    if requested_count < 1 or requested_count > 100:
        raise ValidationError('Number of questions must be between 1 and 100.')

    qs = get_eligible_questions_queryset(
        course=course,
        exam_types=exam_types,
        year=year,
        topic=topic,
        difficulty=difficulty,
        question_type=question_type,
    ).select_related('collection').prefetch_related('options')

    eligible_ids = [
        q.pk
        for q in qs
        if is_valid_question_text(
            q.prompt_text,
            collection_title=q.collection.title,
            options=list(q.options.all()),
        )
    ]
    available_count = len(eligible_ids)

    if available_count == 0:
        raise ValidationError(
            'No published questions match your selected criteria. Try broadening the exam types, year, topic, or difficulty.'
        )

    actual_count = min(requested_count, available_count)
    selected_ids = random.sample(eligible_ids, actual_count)

    selected_questions_by_id = {
        q.pk: q
        for q in Question.objects.filter(pk__in=selected_ids)
        .select_related('collection', 'topic')
        .prefetch_related('options')
    }
    ordered_questions = [selected_questions_by_id[qid] for qid in selected_ids]

    clean_title = title.strip()
    if not clean_title:
        clean_title = f'{course.code} Practice Set ({actual_count} Qs)'

    filters_snapshot = {
        'exam_types': exam_types or [],
        'year': year,
        'topic': topic.name if topic else None,
        'difficulty': difficulty or None,
    }

    practice_set = PracticeSet.objects.create(
        user=user,
        course=course,
        course_code_snapshot=course.code,
        course_name_snapshot=course.name,
        title=clean_title,
        filters_snapshot=filters_snapshot,
        requested_count=requested_count,
        actual_count=actual_count,
    )

    items_to_create = []
    for idx, q in enumerate(ordered_questions, start=1):
        hide_ans = bool(q.hide_answer_key)
        options_snap = [
            {
                'label': opt.label,
                'text': opt.text,
                **({'is_correct': opt.is_correct} if not hide_ans else {}),
            }
            for opt in q.options.all()
        ]
        items_to_create.append(
            PracticeSetItem(
                practice_set=practice_set,
                source_question=q,
                order=idx,
                original_question_number=q.question_number,
                source_label_snapshot=f'{q.collection.title} • Q{q.question_number}',
                topic_snapshot=q.topic.name if q.topic else '',
                difficulty_snapshot=q.get_difficulty_display(),
                question_type_snapshot=q.get_question_type_display(),
                prompt_snapshot=clean_question_text(q.prompt_text),
                latex_snapshot=q.latex_expression,
                options_snapshot=options_snap,
                answer_key_snapshot='' if hide_ans else q.answer_key,
                explanation_snapshot='' if hide_ans else q.explanation,
                answer_hidden_snapshot=hide_ans,
            )
        )

    PracticeSetItem.objects.bulk_create(items_to_create)

    was_truncated = actual_count < requested_count
    notice = None
    if was_truncated:
        notice = (
            f'You requested {requested_count} questions, but only {available_count} matching '
            f'published question(s) were available. All {actual_count} have been included.'
        )

    return PracticeGenerationResult(
        practice_set=practice_set,
        was_truncated=was_truncated,
        available_count=available_count,
        notice=notice,
    )
