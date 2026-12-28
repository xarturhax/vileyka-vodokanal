import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=180)

    def __str__(self):
        return self.title


class Version(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, related_name="versions", on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    filename = models.CharField(max_length=255)
    kind = models.CharField(max_length=4)
    size = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["document", "number"], name="version_number"),
            models.UniqueConstraint(fields=["document", "digest"], name="version_digest"),
            models.CheckConstraint(
                condition=Q(number__gte=1, size__gte=1, kind__in=["pdf", "txt", "docx"]),
                name="valid_version",
            ),
        ]

    def __str__(self):
        return f"{self.filename} · {self.number}"


class Job(models.Model):
    class State(models.TextChoices):
        QUEUED = "queued", "В очереди"
        RUNNING = "running", "Обработка"
        READY = "ready", "Готово"
        PARTIAL = "partial", "Нужна сверка"
        FAILED = "failed", "Не обработан"

    version = models.OneToOneField(Version, primary_key=True, on_delete=models.PROTECT)
    state = models.CharField(max_length=10, choices=State, default=State.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    lease = models.UUIDField(null=True)
    expires = models.DateTimeField(null=True)
    error = models.CharField(max_length=32, blank=True)
    parser = models.CharField(max_length=80, blank=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["state", "updated"])]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(state="running", lease__isnull=False, expires__isnull=False)
                    | Q(
                        state__in=["queued", "ready", "partial", "failed"],
                        lease__isnull=True,
                        expires__isnull=True,
                    )
                ),
                name="lease_only_when_running",
            )
        ]

    def __str__(self):
        return f"{self.version_id} · {self.state}"

    @property
    def readable(self):
        return self.state in (self.State.READY, self.State.PARTIAL)

    @property
    def message(self):
        return {
            "invalid": "Не удалось прочитать файл. Проверьте формат и загрузите исправленную версию.",
            "restricted": "Файл содержит неподдерживаемые элементы или защищён паролем.",
            "limit": "Документ превышает ограничения обработки. Разделите его на части.",
            "integrity": "Оригинал отсутствует или повреждён. Обратитесь к администратору.",
            "unavailable": "Обработчик не завершил проверку. Обратитесь к администратору.",
            "empty": "Нет доступного текста либо есть страницы без текста. Распознавание сканов пока недоступно.",
        }.get(self.error, "")


class Block(models.Model):
    job = models.ForeignKey(Job, related_name="blocks", on_delete=models.PROTECT)
    position = models.PositiveIntegerField()
    locator = models.CharField(max_length=100)
    text = models.TextField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "position"], name="block_position")]

    def __str__(self):
        return self.locator


class Event(models.Model):
    version = models.ForeignKey(Version, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.action
