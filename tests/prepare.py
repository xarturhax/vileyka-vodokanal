"""Seed disposable databases using only the profile owner's connection."""

import os
from unittest.mock import patch

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connection


def main():
    if os.environ.get("VK_TEST") != "1" or not settings.OWNER_MODE:
        raise RuntimeError("Run scripts/check.py on an isolated cluster.")
    django.setup()
    from accounts.models import User

    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        db = "core" if settings.PORTAL == "staff" else "citizens"
        if cursor.fetchone() != (db, f"{db}_owner") or User.objects.exists():
            raise RuntimeError("Expected a fresh database for this profile.")
        tables = connection.introspection.table_names()
        if any(name.startswith("documents_") for name in tables) != (settings.PORTAL == "staff"):
            raise RuntimeError("Wrong document migration set")
        if any(name.startswith("assistant_") for name in tables) != (settings.PORTAL == "staff"):
            raise RuntimeError("Wrong search migration set")
        cursor.execute("SELECT EXISTS(SELECT FROM pg_extension WHERE extname='vector')")
        if cursor.fetchone() != (settings.PORTAL == "staff",):
            raise RuntimeError("pgvector belongs only in core")
        if ("django_admin_log" in tables) != (settings.PORTAL == "staff"):
            raise RuntimeError("Wrong migration set")
        cursor.execute("SELECT rolcanlogin FROM pg_roles WHERE rolname='catalog_reader'")
        if cursor.fetchone() != (False,):
            raise RuntimeError("Catalog reader must remain disabled until publication support.")

    password = f"Demo-{settings.PORTAL}-4712!"
    with patch("accounts.management.commands.create_account.getpass", return_value=password):
        call_command("create_account", "testperson")
        if settings.PORTAL == "staff":
            call_command("create_account", "second")
            call_command("create_account", "operator", administrator=True)
    User.objects.create_user(username="inactive", password=password, is_active=False)
    User.objects.create_user(username="unassigned", password=password)


if __name__ == "__main__":
    main()
