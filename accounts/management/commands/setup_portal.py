from django.conf import settings
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


class Command(BaseCommand):
    help = "Применить миграции, создать группы и выдать минимальные права веб-роли."

    def handle(self, *args, **options):
        if not settings.OWNER_MODE:
            raise CommandError("Запускайте через сервис миграций своего профиля.")
        call_command("migrate", interactive=False)
        with transaction.atomic(), connection.cursor() as cursor:
            if settings.PORTAL == "staff":
                Group.objects.get_or_create(name="Сотрудники")
                Group.objects.get_or_create(name="Администраторы")
                cursor.execute("GRANT SELECT ON django_admin_log, django_content_type TO staff_web")
            else:
                Group.objects.get_or_create(name="Граждане")

            # Both identifiers are constants selected by the settings module.
            role = "staff_web" if settings.PORTAL == "staff" else "public_web"
            # runserver checks applied migrations before binding its HTTP port.
            cursor.execute(f"GRANT SELECT ON django_migrations TO {role}")
            cursor.execute(f"GRANT SELECT, UPDATE(last_login) ON accounts_user TO {role}")
            cursor.execute(f"GRANT SELECT ON accounts_user_groups, auth_group TO {role}")
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON django_session TO {role}")
