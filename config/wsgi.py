from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

if settings.OWNER_MODE:
    raise ImproperlyConfigured("Запуск веб-процесса с правами владельца БД запрещён.")

application = get_wsgi_application()
