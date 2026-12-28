import os
import secrets
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parents[2]
DEBUG = False
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"
LANGUAGE_CODE = "ru"
TIME_ZONE = "Europe/Minsk"
USE_TZ = True
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.environ.get("LOCAL_HTTP") != "1"
CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 32
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = False

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.middleware.PortalHeaders",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "accounts.views.portal_context",
            ]
        },
    }
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{validator}"}
    for validator in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

OWNER_MODE = "OWNER_PASSWORD" in os.environ
if OWNER_MODE and ("WEB_PASSWORD" in os.environ or "DJANGO_SECRET_KEY" in os.environ):
    raise ImproperlyConfigured("Разделите окружения веб-процесса и владельца БД.")
WORKER_MODE = os.environ.get("DJANGO_SETTINGS_MODULE") == "config.settings.worker"
if WORKER_MODE and (
    OWNER_MODE or "WEB_PASSWORD" in os.environ or "DJANGO_SECRET_KEY" in os.environ
):
    raise ImproperlyConfigured("Обработчику не нужны секреты порталов.")
SECRET_KEY = (
    secrets.token_urlsafe(54) if OWNER_MODE or WORKER_MODE else os.environ["DJANGO_SECRET_KEY"]
)
ORIGINALS = Path("/data/originals")
SEARCH_MODEL_DIR = Path(os.environ.get("SEARCH_MODEL_DIR", "/models"))
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Требуется отдельный секрет профиля длиной от 50 символов.")


def database(name, web_role):
    return {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": name,
            "HOST": os.environ.get("DB_HOST", "db"),
            "USER": f"{name}_owner" if OWNER_MODE else web_role,
            "PASSWORD": os.environ[
                "WORKER_PASSWORD"
                if WORKER_MODE
                else "OWNER_PASSWORD"
                if OWNER_MODE
                else "WEB_PASSWORD"
            ],
            "OPTIONS": {"connect_timeout": 5},
        }
    }
