"""Site-wide staff login (except health, sync webhooks, and login page)."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.views import redirect_to_login


class StaffLoginRequiredMiddleware:
    """Redirect anonymous users to LOGIN_URL; keeps one remembered session for field tablets."""

    EXEMPT_PREFIXES = (
        "/accounts/login",
        "/accounts/logout",
        "/health/",
        "/sw.js",
        "/api/sync/",
        "/static/",
        "/media/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or "/"
        if any(path.startswith(prefix) for prefix in self.EXEMPT_PREFIXES):
            return self.get_response(request)
        if request.user.is_authenticated:
            return self.get_response(request)
        return redirect_to_login(request.get_full_path(), login_url=settings.LOGIN_URL)