from django.db.models.signals import post_save
from django.dispatch import receiver
from courses.models import UserCourse
from .services import ensure_grade_course


@receiver(post_save, sender=UserCourse)
def create_grade_course_for_user_course(sender, instance, created, **kwargs):
    if created:
        ensure_grade_course(instance)
