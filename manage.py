import os
import sys

from django.core.management import execute_from_command_line

if __name__ == "__main__":
    if not os.environ.get("DJANGO_SETTINGS_MODULE") and not any(
        arg.startswith("--settings") for arg in sys.argv
    ):
        sys.exit("Укажите профиль config.settings.staff или config.settings.public.")
    execute_from_command_line(sys.argv)
