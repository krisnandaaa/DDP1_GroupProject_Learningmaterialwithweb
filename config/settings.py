"""
Django settings for studieasy.
"""

import os
import shutil
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ('1', 'true', 'yes', 'on')


IS_VERCEL = env_bool('VERCEL', default=False) or bool(os.getenv('VERCEL_ENV'))
DEBUG = env_bool('DJANGO_DEBUG', default=False)

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'django-insecure-local-dev-only-change-in-production'
    elif 'collectstatic' in sys.argv:
        SECRET_KEY = 'django-insecure-build-only-collectstatic-placeholder'
    else:
        raise ImproperlyConfigured('DJANGO_SECRET_KEY environment variable must be set when DEBUG is False.')

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',')
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]

if IS_VERCEL:
    for vercel_host in ('studyeasyddp1.vercel.app', '.vercel.app'):
        if vercel_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(vercel_host)
    for vercel_origin in ('https://studyeasyddp1.vercel.app', 'https://*.vercel.app'):
        if vercel_origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(vercel_origin)
    vercel_url = os.getenv('VERCEL_URL', '').strip()
    if vercel_url:
        if vercel_url not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(vercel_url)
        vercel_origin = f'https://{vercel_url}'
        if vercel_origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(vercel_origin)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Domain apps
    'accounts',
    'courses',
    'grade_tracker',
    'question_bank',
    'practice',
    'competitions',
    'dashboard',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.navigation_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

def _database_from_url(database_url: str) -> dict:
    parsed = urlparse(database_url)
    if parsed.scheme not in ('postgres', 'postgresql'):
        raise ImproperlyConfigured(f'Unsupported database URL scheme: {parsed.scheme!r}.')
    query = parse_qs(parsed.query)
    config = {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': unquote(parsed.path.lstrip('/')),
        'USER': unquote(parsed.username or ''),
        'PASSWORD': unquote(parsed.password or ''),
        'HOST': parsed.hostname or '127.0.0.1',
        'PORT': str(parsed.port or 5432),
        'CONN_MAX_AGE': int(os.getenv('DB_CONN_MAX_AGE', '0' if IS_VERCEL else '60')),
    }
    options = {}
    if query.get('sslmode'):
        options['sslmode'] = query['sslmode'][-1]
    elif IS_VERCEL:
        options['sslmode'] = 'require'
    if options:
        config['OPTIONS'] = options
    return config


DB_ENGINE = os.getenv('DB_ENGINE', '').strip().lower()
DATABASE_URL = os.getenv('DATABASE_URL', '').strip() or os.getenv('POSTGRES_URL', '').strip()

if DATABASE_URL and DB_ENGINE != 'sqlite':
    DATABASES = {'default': _database_from_url(DATABASE_URL)}
elif DB_ENGINE in ('postgres', 'postgresql', 'django.db.backends.postgresql'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DB_NAME', 'academic_hub'),
            'USER': os.getenv('DB_USER', 'postgres'),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', '127.0.0.1'),
            'PORT': os.getenv('DB_PORT', '5432'),
            'CONN_MAX_AGE': int(os.getenv('DB_CONN_MAX_AGE', '0' if IS_VERCEL else '60')),
        }
    }
else:
    sqlite_name = os.getenv('SQLITE_PATH', 'db.sqlite3')
    sqlite_path = BASE_DIR / sqlite_name
    if IS_VERCEL:
        tmp_sqlite = Path('/tmp') / Path(sqlite_name).name
        if sqlite_path.exists() and not tmp_sqlite.exists():
            shutil.copy2(sqlite_path, tmp_sqlite)
        sqlite_path = tmp_sqlite
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': sqlite_path,
        }
    }

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'dashboard:index'
LOGOUT_REDIRECT_URL = 'dashboard:index'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Jakarta'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'
        if not DEBUG
        else 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
}
WHITENOISE_USE_FINDERS = env_bool('WHITENOISE_USE_FINDERS', default=IS_VERCEL)

MEDIA_URL = '/media/'
MEDIA_ROOT = Path('/tmp/studyeasy_media') if IS_VERCEL else (BASE_DIR / 'media')
PROTECTED_MEDIA_ROOT = Path('/tmp/studyeasy_protected_media') if IS_VERCEL else (BASE_DIR / 'protected_media')

MAX_PDF_UPLOAD_MB = int(os.getenv('MAX_PDF_UPLOAD_MB', '15'))
MAX_PDF_UPLOAD_BYTES = MAX_PDF_UPLOAD_MB * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = max(MAX_PDF_UPLOAD_BYTES + 1024 * 1024, 16 * 1024 * 1024)

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Security headers & cookies
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', default=True)
    SESSION_COOKIE_SECURE = env_bool('DJANGO_SESSION_COOKIE_SECURE', default=True)
    CSRF_COOKIE_SECURE = env_bool('DJANGO_CSRF_COOKIE_SECURE', default=True)
    SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_HSTS_SECONDS', '31536000'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
