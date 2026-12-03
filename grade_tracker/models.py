from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from courses.models import UserCourse


class GradeScale(models.Model):
    """Configurable grading scale mapping numeric thresholds to letter grades & GPA points."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='grade_scales',
    )
    name = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_default', 'name']

    def __str__(self) -> str:
        return self.name


class GradeScaleRule(models.Model):
    """Individual letter-grade threshold inside a GradeScale."""

    scale = models.ForeignKey(
        GradeScale,
        on_delete=models.CASCADE,
        related_name='rules',
    )
    letter_grade = models.CharField(max_length=5)
    min_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
    )
    grade_point = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('4.00'))],
    )

    class Meta:
        ordering = ['-min_score']
        constraints = [
            models.UniqueConstraint(fields=['scale', 'letter_grade'], name='unique_letter_per_scale'),
            models.UniqueConstraint(fields=['scale', 'min_score'], name='unique_min_score_per_scale'),
        ]

    def __str__(self) -> str:
        return f'{self.letter_grade} (>= {self.min_score}, {self.grade_point})'


class GradeCourse(models.Model):
    """Personal grading configuration for a student's tracked course."""

    user_course = models.OneToOneField(
        UserCourse,
        on_delete=models.CASCADE,
        related_name='grade_course',
    )
    target_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('85.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
    )
    grade_scale = models.ForeignKey(
        GradeScale,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='grade_courses',
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f'Grades for {self.user_course}'


class AssessmentComponent(models.Model):
    """Weighted assessment item inside a student's GradeCourse."""

    grade_course = models.ForeignKey(
        GradeCourse,
        on_delete=models.CASCADE,
        related_name='components',
    )
    name = models.CharField(max_length=120)
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
    )
    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
    )
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'id']

    @property
    def is_graded(self) -> bool:
        return self.score is not None

    @property
    def weighted_contribution(self) -> Decimal | None:
        if self.score is None:
            return None
        return (self.weight * self.score / Decimal('100')).quantize(Decimal('0.01'))

    def __str__(self) -> str:
        score_display = f'{self.score}' if self.score is not None else 'Not graded'
        return f'{self.name} ({self.weight}%): {score_display}'
