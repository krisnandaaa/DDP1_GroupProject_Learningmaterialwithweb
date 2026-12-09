from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils.text import slugify
from courses.models import Course


protected_pdf_storage = FileSystemStorage(location=settings.PROTECTED_MEDIA_ROOT)


def get_protected_pdf_storage():
    """Return protected storage instance without baking OS-specific paths into migrations."""
    return protected_pdf_storage


class Topic(models.Model):
    """Subject topic within a global course."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='topics')
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, blank=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['course', 'name'], name='unique_topic_name_per_course'),
            models.UniqueConstraint(fields=['course', 'slug'], name='unique_topic_slug_per_course'),
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if not self.slug:
            self.slug = slugify(self.name)[:140] or 'topic'
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.course.code} — {self.name}'


class ExamCollection(models.Model):
    """Collection of historical examination questions (e.g., UTS 2024)."""

    EXAM_UTS = 'UTS'
    EXAM_UAS = 'UAS'
    EXAM_QUIZ = 'QUIZ'
    EXAM_MIDTERM = 'MIDTERM'
    EXAM_FINAL = 'FINAL'
    EXAM_OTHER = 'OTHER'
    EXAM_TYPE_CHOICES = [
        (EXAM_UTS, 'UTS'),
        (EXAM_UAS, 'UAS'),
        (EXAM_QUIZ, 'Quiz'),
        (EXAM_MIDTERM, 'Midterm'),
        (EXAM_FINAL, 'Final'),
        (EXAM_OTHER, 'Other'),
    ]

    SEM_ODD = 'ODD'
    SEM_EVEN = 'EVEN'
    SEM_SHORT = 'SHORT'
    SEMESTER_CHOICES = [
        (SEM_ODD, 'Odd (Ganjil)'),
        (SEM_EVEN, 'Even (Genap)'),
        (SEM_SHORT, 'Short (Pendek)'),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='exam_collections')
    exam_type = models.CharField(max_length=20, choices=EXAM_TYPE_CHOICES, db_index=True)
    year = models.PositiveIntegerField(db_index=True)
    semester = models.CharField(max_length=15, choices=SEMESTER_CHOICES, default=SEM_ODD)
    title = models.CharField(max_length=200, blank=True)
    is_published = models.BooleanField(default=False, db_index=True)
    source_pdf = models.FileField(
        upload_to='exam_pdfs/%Y/%m/',
        storage=get_protected_pdf_storage,
        null=True,
        blank=True,
    )
    source_url = models.URLField(
        max_length=500,
        blank=True,
        help_text='Optional online reference link (e.g. Google Drive PDF URL).',
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_collections',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-year', 'exam_type', '-created_at']
        indexes = [
            models.Index(fields=['course', 'is_published']),
            models.Index(fields=['exam_type', 'year']),
        ]

    def save(self, *args, **kwargs):
        if not self.title.strip():
            self.title = f'{self.get_exam_type_display()} {self.year} ({self.get_semester_display()})'
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.course.code} — {self.title}'


class PDFExtractionDraft(models.Model):
    """Temporary extraction staging record awaiting administrator review before publishing."""

    STATUS_PENDING = 'PENDING_REVIEW'
    STATUS_CONFIRMED = 'CONFIRMED'
    STATUS_DISCARDED = 'DISCARDED'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending Review'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_DISCARDED, 'Discarded'),
    ]

    collection = models.ForeignKey(
        ExamCollection,
        on_delete=models.CASCADE,
        related_name='extraction_drafts',
    )
    raw_text = models.TextField()
    extracted_items = models.JSONField(default=list)
    page_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'Draft for {self.collection} ({self.status})'


class Question(models.Model):
    """Centralized exam question belonging to an ExamCollection."""

    DIFF_EASY = 'EASY'
    DIFF_MEDIUM = 'MEDIUM'
    DIFF_HARD = 'HARD'
    DIFFICULTY_CHOICES = [
        (DIFF_EASY, 'Easy'),
        (DIFF_MEDIUM, 'Medium'),
        (DIFF_HARD, 'Hard'),
    ]

    TYPE_MCQ = 'MCQ'
    TYPE_SHORT = 'SHORT_ANSWER'
    TYPE_ESSAY = 'ESSAY'
    QUESTION_TYPE_CHOICES = [
        (TYPE_MCQ, 'Multiple Choice'),
        (TYPE_SHORT, 'Short Answer'),
        (TYPE_ESSAY, 'Long Answer / Essay'),
    ]

    collection = models.ForeignKey(
        ExamCollection,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    question_number = models.PositiveIntegerField(default=1)
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
    )
    difficulty = models.CharField(
        max_length=15,
        choices=DIFFICULTY_CHOICES,
        default=DIFF_MEDIUM,
        db_index=True,
    )
    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPE_CHOICES,
        default=TYPE_ESSAY,
        db_index=True,
    )
    prompt_text = models.TextField()
    latex_expression = models.TextField(blank=True)
    answer_key = models.TextField(blank=True)
    explanation = models.TextField(blank=True)
    hide_answer_key = models.BooleanField(
        default=False,
        help_text='When enabled, students cannot view the answer key in Question Bank or Practice Sets.',
    )
    is_published = models.BooleanField(default=False, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_questions',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['collection', 'question_number', 'id']
        indexes = [
            models.Index(fields=['collection', 'is_published']),
            models.Index(fields=['topic', 'difficulty']),
        ]

    def __str__(self) -> str:
        return f'{self.collection} — Q{self.question_number}'


class QuestionOption(models.Model):
    """Multiple choice option attached to a Question."""

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options')
    label = models.CharField(max_length=5)
    text = models.TextField()
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ['label', 'id']

    def __str__(self) -> str:
        return f'{self.label}. {self.text[:40]}'


class QuestionImage(models.Model):
    """Optional diagram or figure attached to a Question."""

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='question_images/%Y/%m/')
    caption = models.CharField(max_length=200, blank=True)

    def __str__(self) -> str:
        return f'Image for {self.question}'
