from django.apps import AppConfig


class GradeTrackerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'grade_tracker'

    def ready(self):
        import grade_tracker.signals  # noqa: F401
