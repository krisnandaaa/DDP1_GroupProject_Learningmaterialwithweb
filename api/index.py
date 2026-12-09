"""Vercel serverless WSGI entrypoint for studieasy."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402


def _ensure_vercel_ephemeral_sqlite() -> None:
    """Initialize /tmp SQLite on Vercel cold start only when no Postgres DB is configured."""
    if not os.getenv('VERCEL'):
        return
    db_cfg = settings.DATABASES.get('default', {})
    if db_cfg.get('ENGINE') != 'django.db.backends.sqlite3':
        return
    import django

    django.setup()
    db_path = Path(db_cfg.get('NAME', ''))
    if not db_path.exists():
        call_command('migrate', interactive=False, verbosity=0)

    from accounts.bootstrap import ensure_admin_from_env

    ensure_admin_from_env()


_ensure_vercel_ephemeral_sqlite()

application = get_wsgi_application()
app = application
