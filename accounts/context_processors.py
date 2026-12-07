def navigation_context(request):
    """Provide active section, role, and guest-mode helpers across all templates."""
    user = getattr(request, 'user', None)
    is_authenticated = bool(user and user.is_authenticated)
    is_admin = bool(
        is_authenticated and (getattr(user, 'is_administrator', False) or user.is_staff)
    )
    resolver_match = getattr(request, 'resolver_match', None)
    app_name = resolver_match.app_name if resolver_match else ''
    url_name = resolver_match.url_name if resolver_match else ''
    return {
        'is_admin_user': is_admin,
        'is_guest_user': not is_authenticated,
        'is_auth_page': app_name == 'accounts' and url_name in ('login', 'register'),
        'active_app': app_name,
    }
