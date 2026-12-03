from functools import wraps
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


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
