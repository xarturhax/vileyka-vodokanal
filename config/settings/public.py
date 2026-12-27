from .base import *  # noqa: F403
from .base import INSTALLED_APPS, database

PORTAL = "public"
ROOT_URLCONF = "public_portal.urls"
ALLOWED_HOSTS = ["public.localhost"]
INSTALLED_APPS = [*INSTALLED_APPS, "public_portal"]
SESSION_COOKIE_NAME = "vk_public_session"
CSRF_COOKIE_NAME = "vk_public_csrf"
DATABASES = database("citizens", "public_web")
