"""Vercel serverless WSGI entrypoint for studieasy."""

import os
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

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


_ensure_vercel_ephemeral_sqlite()

application = _VercelPathRestoreMiddleware(get_wsgi_application())
app = application
