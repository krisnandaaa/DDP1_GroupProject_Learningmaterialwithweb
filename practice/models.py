from django.conf import settings
from django.db import models
from courses.models import Course
from question_bank.models import Question


class PracticeSet(models.Model):
    """Personal practice set generated from the centralized Question Bank."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='practice_sets',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='practice_sets',
    )
    course_code_snapshot = models.CharField(max_length=32, blank=True)
    course_name_snapshot = models.CharField(max_length=200, blank=True)
    title = models.CharField(max_length=200)
    filters_snapshot = models.JSONField(default=dict)
    requested_count = models.PositiveIntegerField(default=10)
    actual_count = models.PositiveIntegerField(default=0)
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self) -> str:
        return f'{self.title} ({self.user.username})'


class PracticeSetItem(models.Model):
    """
    Snapshot of a selected question inside a PracticeSet.
    Preserves question content and metadata even if the source question is later modified or unpublished.
    """

    practice_set = models.ForeignKey(
        PracticeSet,
        on_delete=models.CASCADE,
        related_name='items',
    )
    source_question = models.ForeignKey(
        Question,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='practice_items',
    )
    order = models.PositiveIntegerField()

    # Immutable snapshots captured at generation time
    original_question_number = models.PositiveIntegerField(default=1)
    source_label_snapshot = models.CharField(max_length=220)
    topic_snapshot = models.CharField(max_length=120, blank=True)
    difficulty_snapshot = models.CharField(max_length=20, blank=True)
    question_type_snapshot = models.CharField(max_length=25, blank=True)
    prompt_snapshot = models.TextField()
    latex_snapshot = models.TextField(blank=True)
    options_snapshot = models.JSONField(default=list)
    answer_key_snapshot = models.TextField(blank=True)
    explanation_snapshot = models.TextField(blank=True)
    answer_hidden_snapshot = models.BooleanField(default=False)

    # Personal student practice tracking
    user_answer = models.TextField(blank=True)
    is_flagged = models.BooleanField(default=False)
    is_reviewed = models.BooleanField(default=False)

    class Meta:
        ordering = ['order', 'id']
        constraints = [
            models.UniqueConstraint(fields=['practice_set', 'order'], name='unique_order_per_practice_set'),
        ]

    def __str__(self) -> str:
        return f'{self.practice_set.title} — #{self.order}'
