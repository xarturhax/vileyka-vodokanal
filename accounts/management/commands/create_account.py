from getpass import getpass

from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from accounts.models import User


class Command(BaseCommand):
    help = "Создать активную учётную запись в текущем портале."

    def add_arguments(self, parser):
        parser.add_argument("username")
        if settings.PORTAL == "staff":
            parser.add_argument("--administrator", action="store_true")

    def handle(self, username, **options):
        if not settings.OWNER_MODE:
            raise CommandError("Создание доступно только через сервис миграций.")
        admin = options.get("administrator", False)
        group = "Граждане"
        if settings.PORTAL == "staff":
            group = "Администраторы" if admin else "Сотрудники"
        user = User(username=User.normalize_username(username), is_staff=admin)
        password = getpass("Пароль: ")
        if password != getpass("Повторите пароль: "):
            raise CommandError("Пароли различаются.")
        try:
            validate_password(password, user)
            user.set_password(password)
            user.full_clean()
            with transaction.atomic():
                user.save()
                user.groups.add(Group.objects.get(name=group))
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        except IntegrityError as error:
            raise CommandError("Имя уже занято.") from error
        self.stdout.write(f"Учётная запись создана. Группа «{group}».")
