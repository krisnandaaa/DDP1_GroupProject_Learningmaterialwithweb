from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _auto_seed_after_migrate(sender, **kwargs):
    from question_bank.seed_service import is_test_environment, seed_pacil_question_bank

    if is_test_environment():
        return
    try:
        seed_pacil_question_bank(force=False)
    except Exception:
        # Keep migrate resilient if database tables are partially migrated
        pass


class QuestionBankConfig(AppConfig):
    name = 'question_bank'

    def ready(self):
        post_migrate.connect(_auto_seed_after_migrate, sender=self)
