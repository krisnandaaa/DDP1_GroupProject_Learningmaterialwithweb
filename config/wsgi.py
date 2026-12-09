"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application`` (and ``app`` for Vercel).
"""

import os
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')


def _ensure_vercel_ephemeral_sqlite() -> None:
    """Initialize /tmp SQLite on Vercel cold start only when no Postgres DB is configured."""
    if not os.getenv('VERCEL'):
        return
    db_cfg = settings.DATABASES.get('default', {})
    if db_cfg.get('ENGINE') != 'django.db.backends.sqlite3':
        return
    db_path = Path(db_cfg.get('NAME', ''))
    if not db_path.exists() or db_path.stat().st_size == 0:
        call_command('migrate', interactive=False, verbosity=0)

    from courses.models import Course
    from question_bank.seed_service import seed_pacil_question_bank

    if not Course.objects.exists():
        seed_pacil_question_bank(force=False)

    from accounts.bootstrap import ensure_admin_from_env

    ensure_admin_from_env()


class _VercelPathRestoreMiddleware:
    """Restore original PATH_INFO when Vercel rewrites /(.*) to /api/index.py?__vercel_path=/..."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        query_string = environ.get('QUERY_STRING', '')
        path_info = environ.get('PATH_INFO', '/')

        if '__vercel_path=' in query_string:
            pairs = parse_qsl(query_string, keep_blank_values=True)
            restored_path = None
            remaining = []
            for key, value in pairs:
                if key == '__vercel_path' and restored_path is None:
                    restored_path = value
                else:
                    remaining.append((key, value))
            if restored_path is not None:
                if not restored_path.startswith('/'):
                    restored_path = f'/{restored_path}'
                environ['PATH_INFO'] = restored_path
                environ['QUERY_STRING'] = urlencode(remaining)
        elif path_info in ('/api/index', '/api/index.py'):
            environ['PATH_INFO'] = '/'

        return self.wsgi_app(environ, start_response)


_django_wsgi = get_wsgi_application()
_ensure_vercel_ephemeral_sqlite()

application = _VercelPathRestoreMiddleware(_django_wsgi)
app = application
