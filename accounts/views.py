from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.views import LoginView, LogoutView
from django.core.cache import cache
from django.shortcuts import render
from django.utils.crypto import salted_hmac

from accounts.models import User


def portal_context(request):
    return {"portal": settings.PORTAL}


def error_page(request, exception=None, *, status=500):
    return render(request, "error.html", {"status": status}, status=status)


def csrf_failure(request, reason=""):
    return error_page(request, status=403)


class SignIn(LoginView):
    template_name = "login.html"
    # Local single-process development server. Both keys expire independently.
    window = 300

    def post(self, request, *args, **kwargs):
        username = User.normalize_username(request.POST.get("username", "")[:256].strip())
        limits = [
            ("address", request.META["REMOTE_ADDR"], 40),
            ("username", username.casefold(), 10),
        ]
        for kind, value, limit in limits:
            key = salted_hmac(f"login-{kind}", value).hexdigest()
            if not cache.add(key, 1, self.window) and cache.incr(key) > limit:
                response = error_page(request, status=429)
                response["Retry-After"] = str(self.window)
                return response
        return super().post(request, *args, **kwargs)


class SignOut(LogoutView):
    http_method_names = ["post", "options"]


def require_group(request, group):
    if request.user.groups.filter(name=group).exists():
        return None
    logout(request)
    return error_page(request, status=403)
