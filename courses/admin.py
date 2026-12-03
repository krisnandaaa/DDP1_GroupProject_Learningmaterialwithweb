from django.contrib import admin
from .models import Course, UserCourse


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'department', 'default_credits', 'is_active', 'updated_at')
    list_filter = ('is_active', 'department')
    search_fields = ('code', 'name', 'department')


@admin.register(UserCourse)
class UserCourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'user', 'credits', 'semester', 'is_active')
    list_filter = ('is_active', 'semester')
    search_fields = ('code', 'name', 'user__username')
