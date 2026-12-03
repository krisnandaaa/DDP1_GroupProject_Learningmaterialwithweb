def navigation_context(request):
    """Provide active section & role helpers across all templates."""
    user = getattr(request, 'user', None)
    is_admin = bool(
        user and user.is_authenticated and (getattr(user, 'is_administrator', False) or user.is_staff)
    )
    resolver_match = getattr(request, 'resolver_match', None)
    app_name = resolver_match.app_name if resolver_match else ''
    return {
        'is_admin_user': is_admin,
        'active_app': app_name,
    }
