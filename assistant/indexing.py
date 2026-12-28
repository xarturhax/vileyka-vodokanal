"""Idempotent batches for the existing document worker. Model calls run outside transactions."""

from django.db.models import Exists, OuterRef

from documents.models import Block, Job

from . import encoder
from .models import Embedding, Passage
from .text import PROFILE, segments


def missing_passages():
    indexed = Passage.objects.filter(block_id=OuterRef("pk"), profile=PROFILE)
    return (
        Block.objects.filter(job__state__in=[Job.State.READY, Job.State.PARTIAL])
        .exclude(text="")
        .filter(~Exists(indexed))
    )


def missing_vectors():
    indexed = Embedding.objects.filter(passage_id=OuterRef("pk"), fingerprint=encoder.FINGERPRINT)
    return Passage.objects.filter(profile=PROFILE).filter(~Exists(indexed))


def index_batch():
    blocks = list(
        missing_passages().order_by("pk").values_list("pk", "text", "job__version__filename")[:64]
    )
    if blocks:
        passages = [
            Passage(
                block_id=pk,
                caption=caption,
                profile=PROFILE,
                start=start,
                end=end,
                text=text,
                codes=codes,
            )
            for pk, body, caption in blocks
            for start, end, text, codes in segments(body)
        ]
        Passage.objects.bulk_create(passages, batch_size=200, ignore_conflicts=True)
    rows = list(missing_vectors().order_by("pk").values_list("pk", "text")[:8])
    if not rows:
        return bool(blocks)
    try:
        vectors = encoder.embed([text for _, text in rows], "passage")
    except encoder.Offline:
        return bool(blocks)
    Embedding.objects.bulk_create(
        [
            Embedding(passage_id=pk, fingerprint=encoder.FINGERPRINT, value=vector)
            for (pk, _), vector in zip(rows, vectors, strict=True)
        ],
        ignore_conflicts=True,
    )
    return True
