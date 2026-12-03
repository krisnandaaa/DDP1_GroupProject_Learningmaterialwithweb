from django.contrib import admin
from .models import PracticeSet, PracticeSetItem


class PracticeSetItemInline(admin.TabularInline):
    model = PracticeSetItem
    extra = 0


@admin.register(PracticeSet)
class PracticeSetAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'course_code_snapshot', 'actual_count', 'is_completed', 'created_at')
    list_filter = ('is_completed', 'course_code_snapshot')
    inlines = (PracticeSetItemInline,)
