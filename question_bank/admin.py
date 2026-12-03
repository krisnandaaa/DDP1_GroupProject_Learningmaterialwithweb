from django.contrib import admin
from .models import (
    ExamCollection,
    PDFExtractionDraft,
    Question,
    QuestionImage,
    QuestionOption,
    Topic,
)


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'course', 'slug')
    list_filter = ('course',)


@admin.register(ExamCollection)
class ExamCollectionAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'exam_type', 'year', 'semester', 'is_published')
    list_filter = ('course', 'exam_type', 'year', 'is_published')


class QuestionOptionInline(admin.TabularInline):
    model = QuestionOption
    extra = 0


class QuestionImageInline(admin.TabularInline):
    model = QuestionImage
    extra = 0


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('collection', 'question_number', 'topic', 'difficulty', 'question_type', 'is_published', 'hide_answer_key')
    list_filter = ('is_published', 'difficulty', 'question_type', 'collection__course')
    inlines = (QuestionOptionInline, QuestionImageInline)


@admin.register(PDFExtractionDraft)
class PDFExtractionDraftAdmin(admin.ModelAdmin):
    list_display = ('collection', 'page_count', 'status', 'created_at')
