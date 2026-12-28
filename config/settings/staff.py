from .base import *  # noqa: F403
from .base import INSTALLED_APPS, MIDDLEWARE, database

PORTAL = "staff"
ROOT_URLCONF = "staff_portal.urls"
ALLOWED_HOSTS = ["staff.localhost"]
INSTALLED_APPS = [
    *INSTALLED_APPS,
    "staff_portal",
    "documents",
    "assistant",
    "django.contrib.admin.apps.SimpleAdminConfig",
]
SESSION_COOKIE_NAME = "vk_staff_session"
CSRF_COOKIE_NAME = "vk_staff_csrf"
MIDDLEWARE = [*MIDDLEWARE[:2], "documents.middleware.UploadLimit", *MIDDLEWARE[2:]]
DATA_UPLOAD_MAX_NUMBER_FILES = 1
DATABASES = database("core", "staff_web")
