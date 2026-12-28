import hashlib
import os
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.shortcuts import get_object_or_404

from .models import Document, Event, Job, Version

MAX_BYTES = 10 * 1024 * 1024


def read_original(version):
    with (settings.ORIGINALS / version.id.hex).open("rb") as file:
        data = file.read(MAX_BYTES + 1)
    if len(data) != version.size or hashlib.sha256(data).hexdigest() != version.digest:
        raise OSError("integrity")
    return data


def store_upload(user, upload, document_id=None):
    if not upload or not 0 < upload.size <= MAX_BYTES:
        raise ValidationError("Выберите непустой файл размером до 10 МиБ.")
    filename = Path(upload.name).name
    kind = Path(filename).suffix[1:].lower()
    if kind not in {"pdf", "txt", "docx"} or not filename.isprintable():
        raise ValidationError("Поддерживаются только PDF, DOCX и TXT в кодировке UTF-8.")
    data = upload.read(MAX_BYTES + 1)
    if (
        len(data) != upload.size
        or (kind == "txt" and data.startswith((b"%PDF-", b"PK\x03\x04")))
        or (kind == "pdf" and not data.startswith(b"%PDF-"))
        or (kind == "docx" and not data.startswith(b"PK\x03\x04"))
    ):
        raise ValidationError("Содержимое файла не соответствует его формату.")
    digest = hashlib.sha256(data).hexdigest()
    created = None
    try:
        with transaction.atomic():
            # Serialize version numbers and identical uploads only within this archive.
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [user.pk])
            if document_id:
                document = get_object_or_404(Document, pk=document_id, owner=user)
            else:
                document = None
            previous = Version.objects.filter(document__owner=user, digest=digest).first()
            if previous:
                Event.objects.create(version=previous, actor=user, action="duplicate")
                return previous, False
            if document is None:
                document = Document.objects.create(owner=user, title=Path(filename).stem[:180])
            last = document.versions.order_by("-number").values_list("number", flat=True).first()
            version = Version.objects.create(
                document=document,
                number=(last or 0) + 1,
                filename=filename,
                kind=kind,
                size=len(data),
                digest=digest,
            )
            path = settings.ORIGINALS / version.id.hex
            with path.open("xb") as file:
                created = path
                os.fchmod(file.fileno(), 0o400)
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            Job.objects.create(version=version)
            Event.objects.create(version=version, actor=user, action="upload")
            return version, True
    except Exception:
        if created is not None:
            created.unlink(missing_ok=True)
        raise
