"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named ``application`` (and ``app`` for Vercel).
"""

import os
from urllib.parse import parse_qsl, urlencode

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

_django_asgi = get_asgi_application()

from config.vercel_bootstrap import ensure_vercel_runtime_state  # noqa: E402

ensure_vercel_runtime_state()


class _VercelASGIPathRestoreMiddleware:
    """Guard against rewritten /api/index.py paths if any proxy passes __vercel_path."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope.get('type') == 'http':
            raw_qs = scope.get('query_string', b'').decode('latin-1')
            path = scope.get('path', '/')

            if '__vercel_path=' in raw_qs:
                pairs = parse_qsl(raw_qs, keep_blank_values=True)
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
                    scope = {
                        **scope,
                        'path': restored_path,
                        'raw_path': restored_path.encode('utf-8'),
                        'query_string': urlencode(remaining).encode('latin-1'),
                    }
            elif path in ('/api/index', '/api/index.py'):
                scope = {**scope, 'path': '/', 'raw_path': b'/'}

        await self.asgi_app(scope, receive, send)


application = _VercelASGIPathRestoreMiddleware(_django_asgi)
app = application
