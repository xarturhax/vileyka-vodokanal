from .base import *  # noqa: F403
from .base import database

PORTAL = "worker"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "accounts",
    "documents",
    "assistant",
]
DATABASES = database("core", "worker")
MIDDLEWARE = []
