import json
import subprocess
import sys
import uuid
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Block, Event, Job, Version
from .storage import read_original

MAX_ATTEMPTS = 3
PARSER = f"text-v1/pypdf-{version('pypdf')}/defusedxml-{version('defusedxml')}"


@transaction.atomic
def claim():
    now = timezone.now()
    job = (
        Job.objects.select_for_update(skip_locked=True)
        .filter(Q(state=Job.State.QUEUED) | Q(state=Job.State.RUNNING, expires__lte=now))
        .order_by("updated", "pk")
        .first()
    )
    if not job:
        return None
    if job.attempts >= MAX_ATTEMPTS:
        settle(job, "unavailable", [])
        return None
    job.lease = uuid.uuid4()
    job.expires = now + timedelta(seconds=60)
    job.attempts += 1
    job.state = Job.State.RUNNING
    job.parser = PARSER
    job.save()
    return job


def parse(kind, data):
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).with_name("parser.py")), kind],
        input=data,
        env={},
        cwd="/",
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=20,
        check=True,
    )
    payload = json.loads(result.stdout)
    return payload["error"], payload.get("blocks", [])


def settle(job, error, blocks):
    if error == "unavailable" and job.attempts < MAX_ATTEMPTS:
        job.state = Job.State.QUEUED
    elif error and error != "empty":
        job.state = Job.State.FAILED
    else:
        job.state = Job.State.PARTIAL if error else Job.State.READY
        Block.objects.bulk_create(
            [
                Block(job=job, position=i, locator=label, text=text)
                for i, (label, text) in enumerate(blocks, 1)
            ],
            batch_size=200,
        )
    job.error = error if job.state != Job.State.QUEUED else ""
    job.lease = None
    job.expires = None
    job.save()
    Event.objects.create(version_id=job.pk, action=job.state)


@transaction.atomic
def finish(task, error, blocks):
    job = Job.objects.select_for_update().get(pk=task.pk)
    if not task.lease or job.lease != task.lease or job.expires <= timezone.now():
        return False
    settle(job, error, blocks)
    return True


def process_one():
    job = claim()
    if not job:
        return False
    original = Version.objects.only("id", "kind", "digest", "size").get(pk=job.pk)
    try:
        data = read_original(original)
    except OSError:
        return finish(job, "integrity", [])
    try:
        error, blocks = parse(original.kind, data)
    except (OSError, ValueError, subprocess.SubprocessError):
        error, blocks = "unavailable", []
    return finish(job, error, blocks)
