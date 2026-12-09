import os
from django.db import IntegrityError
from accounts.models import User


def ensure_admin_from_env() -> bool:
    """
    Idempotently create or promote an administrator account when
    DJANGO_ADMIN_USERNAME, DJANGO_ADMIN_EMAIL, and DJANGO_ADMIN_PASSWORD
    (or DJANGO_SUPERUSER_* equivalents) are provided via environment variables.
    """
    username = (
        os.getenv('DJANGO_ADMIN_USERNAME') or os.getenv('DJANGO_SUPERUSER_USERNAME') or ''
    ).strip()
    email = (
        os.getenv('DJANGO_ADMIN_EMAIL') or os.getenv('DJANGO_SUPERUSER_EMAIL') or ''
    ).strip()
    password = os.getenv('DJANGO_ADMIN_PASSWORD') or os.getenv('DJANGO_SUPERUSER_PASSWORD') or ''
    if not (username and email and password):
        return False

    try:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': User.ROLE_ADMIN,
                'is_staff': True,
                'is_superuser': True,
            },
        )
    except IntegrityError:
        user = User.objects.filter(email=email).first()
        if user is None:
            return False
        created = False

    if created:
        user.set_password(password)
        user.save(update_fields=['password'])
        return True

    changed_fields = []
    if user.role != User.ROLE_ADMIN:
        user.role = User.ROLE_ADMIN
        changed_fields.append('role')
    if not user.is_staff:
        user.is_staff = True
        changed_fields.append('is_staff')
    if not user.is_superuser:
        user.is_superuser = True
        changed_fields.append('is_superuser')
    if changed_fields:
        user.save(update_fields=changed_fields)
    return True
