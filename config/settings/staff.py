from .base import *  # noqa: F403
from .base import INSTALLED_APPS, database

PORTAL = "staff"
ROOT_URLCONF = "staff_portal.urls"
ALLOWED_HOSTS = ["staff.localhost"]
INSTALLED_APPS = [*INSTALLED_APPS, "staff_portal", "django.contrib.admin.apps.SimpleAdminConfig"]
SESSION_COOKIE_NAME = "vk_staff_session"
CSRF_COOKIE_NAME = "vk_staff_csrf"
DATABASES = database("core", "staff_web")
