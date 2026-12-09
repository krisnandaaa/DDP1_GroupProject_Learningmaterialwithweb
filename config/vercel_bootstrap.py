import logging
import os
from pathlib import Path

from django.conf import settings
from django.core.management import call_command

logger = logging.getLogger(__name__)


def ensure_vercel_runtime_state() -> None:
    """
    On Vercel cold starts with ephemeral /tmp SQLite (when no PostgreSQL URL is set),
    apply migrations, seed the question bank if empty, and ensure env-configured admin exists.
    """
    if not (os.getenv('VERCEL') or os.getenv('VERCEL_ENV')):
        return

    db_cfg = settings.DATABASES.get('default', {})
    if db_cfg.get('ENGINE') != 'django.db.backends.sqlite3':
        return

    db_path = Path(db_cfg.get('NAME', ''))
    if not db_path.exists() or db_path.stat().st_size == 0:
        call_command('migrate', interactive=False, verbosity=0)

    try:
        from courses.models import Course
        from question_bank.seed_service import seed_pacil_question_bank

        if not Course.objects.exists():
            seed_pacil_question_bank(force=False)
    except Exception:
        logger.exception('Failed to auto-seed question bank on Vercel cold start.')

    try:
        from accounts.bootstrap import ensure_admin_from_env

        ensure_admin_from_env()
    except Exception:
        logger.exception('Failed to bootstrap admin account on Vercel cold start.')
