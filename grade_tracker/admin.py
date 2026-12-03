from django.contrib import admin
from .models import AssessmentComponent, GradeCourse, GradeScale, GradeScaleRule


class GradeScaleRuleInline(admin.TabularInline):
    model = GradeScaleRule
    extra = 1


@admin.register(GradeScale)
class GradeScaleAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'is_default', 'created_at')
    inlines = (GradeScaleRuleInline,)


class AssessmentComponentInline(admin.TabularInline):
    model = AssessmentComponent
    extra = 1


@admin.register(GradeCourse)
class GradeCourseAdmin(admin.ModelAdmin):
    list_display = ('user_course', 'target_score', 'grade_scale', 'updated_at')
    inlines = (AssessmentComponentInline,)
