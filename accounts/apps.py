import sys
from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _ensure_admin_after_migrate(sender, **kwargs):
    if 'test' in sys.argv or 'pytest' in sys.modules:
        return
    try:
        from accounts.bootstrap import ensure_admin_from_env

        ensure_admin_from_env()
    except Exception:
        pass


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        import accounts.signals  # noqa: F401
        post_migrate.connect(_ensure_admin_after_migrate, sender=self)
