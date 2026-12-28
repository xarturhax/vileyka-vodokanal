import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from assistant.indexing import index_batch
from documents.processing import process_one


class Command(BaseCommand):
    help = "Обработать очередь закрытых файлов."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        if not settings.WORKER_MODE:
            raise CommandError("Запускайте через сервис worker.")
        while True:
            close_old_connections()
            done = process_one()
            indexed = index_batch()
            if options["once"]:
                return
            if not done and not indexed:
                time.sleep(2)
