import json
import sys
from pathlib import Path
from django.db import transaction
from courses.models import Course
from question_bank.models import ExamCollection, Question, QuestionOption, Topic
from question_bank.services.question_quality import (
    clean_question_text,
    has_corrupted_options,
    is_essay_subquestions_not_mcq,
    is_non_question_text,
    split_embedded_solution,
)


SEED_FILE = Path(__file__).resolve().parent / 'data' / 'pacil_question_bank.json'


def is_test_environment() -> bool:
    """Return True when running under pytest or Django's manage.py test."""
    return ('pytest' in sys.modules) or ('test' in sys.argv)


def seed_pacil_question_bank(force: bool = False) -> dict[str, int]:
    """
    Idempotently seed Fasilkom UI courses, Drive-linked exam collections, and extracted
    questions from question_bank/data/pacil_question_bank.json.
    """
    if not SEED_FILE.exists():
        return {'courses': 0, 'collections': 0, 'questions': 0}

    if not force and ExamCollection.objects.filter(source_url__startswith='https://drive.google.com/').exists():
        return {'courses': 0, 'collections': 0, 'questions': 0}

    payload = json.loads(SEED_FILE.read_text(encoding='utf-8'))
    courses_data = payload.get('courses', [])
    collections_data = payload.get('collections', [])

    created_courses = 0
    created_collections = 0
    created_questions = 0

    with transaction.atomic():
        course_map: dict[str, Course] = {}
        for c in courses_data:
            course, was_created = Course.objects.get_or_create(
                code=c['code'],
                defaults={
                    'name': c['name'],
                    'department': c.get('department', ''),
                    'default_credits': c.get('default_credits', 3),
                    'description': c.get('description', ''),
                    'is_active': True,
                },
            )
            if not was_created and c.get('description') and not course.description:
                course.description = c['description']
                course.save(update_fields=['description', 'updated_at'])
            if was_created:
                created_courses += 1
            course_map[course.code] = course

        topic_cache: dict[tuple[int, str], Topic] = {}

        for col_data in collections_data:
            course = course_map.get(col_data['course_code'])
            if course is None:
                continue

            col, col_created = ExamCollection.objects.get_or_create(
                course=course,
                exam_type=col_data['exam_type'],
                year=col_data['year'],
                semester=col_data['semester'],
                title=col_data['title'],
                defaults={
                    'is_published': True,
                    'source_url': col_data.get('source_url', ''),
                },
            )
            if not col_created:
                changed = False
                if not col.source_url and col_data.get('source_url'):
                    col.source_url = col_data['source_url']
                    changed = True
                if not col.is_published:
                    col.is_published = True
                    changed = True
                if changed:
                    col.save(update_fields=['source_url', 'is_published', 'updated_at'])
                if not force or col.questions.exists():
                    continue
            else:
                created_collections += 1

            topic_name = f"{col.get_exam_type_display()} {col.year}"
            topic_key = (course.pk, topic_name)
            if topic_key not in topic_cache:
                topic_obj, _ = Topic.objects.get_or_create(course=course, name=topic_name)
                topic_cache[topic_key] = topic_obj
            topic = topic_cache[topic_key]

            for q_idx, q_data in enumerate(col_data.get('questions', []), start=1):
                raw_prompt = clean_question_text(q_data.get('prompt') or '')
                prompt, embedded_sol = split_embedded_solution(raw_prompt)
                options = q_data.get('options') or []
                if options and has_corrupted_options(options):
                    continue
                q_type = q_data.get('question_type', Question.TYPE_ESSAY)
                if options and is_essay_subquestions_not_mcq(options):
                    sub_lines = [
                        f"{(o.get('label') or 'a').lower()}. {clean_question_text(o.get('text') or '')}"
                        for o in options
                    ]
                    prompt = (prompt + '\n\n' + '\n'.join(sub_lines)).strip()
                    options = []
                    q_type = Question.TYPE_ESSAY
                if is_non_question_text(prompt, collection_title=col.title):
                    continue
                answer_key = q_data.get('answer_key', '') or embedded_sol
                explanation = q_data.get('explanation', '')
                latex_expr = q_data.get('latex_expression', '')
                if q_type not in dict(Question.QUESTION_TYPE_CHOICES):
                    q_type = Question.TYPE_ESSAY
                difficulty = q_data.get('difficulty', Question.DIFF_MEDIUM)
                if difficulty not in dict(Question.DIFFICULTY_CHOICES):
                    difficulty = Question.DIFF_MEDIUM

                q_topic = topic
                custom_topic = (q_data.get('topic') or '').strip()
                if custom_topic:
                    ct_key = (course.pk, custom_topic)
                    if ct_key not in topic_cache:
                        ct_obj, _ = Topic.objects.get_or_create(course=course, name=custom_topic)
                        topic_cache[ct_key] = ct_obj
                    q_topic = topic_cache[ct_key]

                question = Question.objects.create(
                    collection=col,
                    question_number=q_data.get('number') or q_idx,
                    topic=q_topic,
                    difficulty=difficulty,
                    question_type=q_type,
                    prompt_text=prompt,
                    latex_expression=latex_expr,
                    answer_key=answer_key,
                    explanation=explanation,
                    hide_answer_key=False,
                    is_published=True,
                )
                created_questions += 1

                if options:
                    ans = (q_data.get('answer_key') or '').strip().upper()
                    QuestionOption.objects.bulk_create(
                        [
                            QuestionOption(
                                question=question,
                                label=(opt.get('label') or 'A')[:5],
                                text=clean_question_text(opt.get('text', '')),
                                is_correct=bool(opt.get('is_correct')) or (opt.get('label', '').upper() == ans),
                            )
                            for opt in options
                            if opt.get('text', '').strip()
                        ]
                    )

    return {
        'courses': created_courses,
        'collections': created_collections,
        'questions': created_questions,
    }
