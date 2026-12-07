from functools import wraps
from uuid import uuid4
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db import transaction


GUEST_SESSION_KEY = 'guest_user_id'


def get_actor_user(request, create_guest: bool = False):
    """Return the authenticated user or a session-scoped guest user.

    When ``create_guest`` is False, anonymous visitors without an existing
    guest session receive ``None`` so read-only GET requests avoid DB writes.
    """
    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        return user

    from accounts.models import User, UserProfile

    guest_id = request.session.get(GUEST_SESSION_KEY)
    if guest_id:
        guest = User.objects.filter(
            pk=guest_id,
            is_active=True,
            role=User.ROLE_STUDENT,
        ).first()
        if guest is not None:
            return guest

    if not create_guest:
        return None

    token = uuid4().hex[:10]
    with transaction.atomic():
        guest = User(
            username=f'guest_{token}',
            email=f'guest_{token}@guest.studieasy.local',
            first_name='Guest',
            role=User.ROLE_STUDENT,
        )
        guest.set_unusable_password()
        guest.save()
        UserProfile.objects.get_or_create(user=guest)

    request.session[GUEST_SESSION_KEY] = guest.pk
    return guest


def is_admin_user(user) -> bool:
    """Return True only when user is authenticated and holds admin privileges."""
    if not user or not user.is_authenticated:
        return False
    return bool(getattr(user, 'is_administrator', False) or user.is_staff or user.is_superuser)


def admin_required(view_func):
    """Decorator enforcing login and administrator permissions (HTTP 403 for students)."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not is_admin_user(request.user):
            raise PermissionDenied('Administrator privileges are required to access this resource.')
        return view_func(request, *args, **kwargs)

    return _wrapped


class AdminRequiredMixin(LoginRequiredMixin):
    """CBV mixin enforcing login and administrator privileges (HTTP 403 for students)."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not is_admin_user(request.user):
            raise PermissionDenied('Administrator privileges are required to access this resource.')
        return super().dispatch(request, *args, **kwargs)
