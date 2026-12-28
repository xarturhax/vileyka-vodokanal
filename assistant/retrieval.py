from dataclasses import dataclass

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db import DatabaseError, connection, transaction
from django.db.models import Exists, F, OuterRef
from django.urls import reverse
from pgvector.django import CosineDistance

from documents.models import Job, Version

from . import encoder
from .indexing import missing_passages, missing_vectors
from .models import Passage
from .text import PROFILE, analyze


@dataclass
class Hit:
    caption: str
    locator: str
    number: int
    url: str
    excerpt: str
    lexical: bool
    semantic: bool


def visible(user):
    newer = Version.objects.filter(
        document_id=OuterRef("document_id"), number__gt=OuterRef("number")
    )
    return (
        Version.objects.filter(
            document__owner=user, job__state__in=(Job.State.READY, Job.State.PARTIAL)
        )
        .filter(~Exists(newer))
        .values("pk")
    )


def rrf(*rankings):
    scores = {}
    for ranking in rankings:
        for rank, pk in enumerate(ranking, 1):
            scores[pk] = scores.get(pk, 0) + 1 / (60 + rank)
    return sorted(scores, key=lambda pk: (-scores[pk], pk))


def lexical(scope, words, codes):
    if not words:
        return list(scope.order_by("pk").values_list("pk", flat=True)[:20]) if codes else []
    query = SearchQuery(words, config="russian") | SearchQuery(words, config="simple")
    candidates = scope.annotate(score=SearchRank(F("terms"), query))
    if not codes:
        candidates = candidates.filter(terms=query)
    return list(candidates.order_by("-score", "pk").values_list("pk", flat=True)[:20])


def semantic(scope, vector):
    ranked = scope.filter(vectors__fingerprint=encoder.FINGERPRINT).annotate(
        distance=CosineDistance("vectors__value", vector)
    )
    # Pilot cutoff for E5 on the synthetic corpus. Not a probability of relevance.
    ranked = ranked.filter(distance__lte=0.16)
    return list(ranked.order_by("distance", "pk").values_list("pk", flat=True)[:20])


def hits(scope, words, vectors):
    ranking = rrf(words, vectors)
    selected = scope.filter(pk__in=ranking).values(
        "pk",
        "caption",
        "block_id",
        "block__locator",
        "block__position",
        "block__job_id",
        "block__job__version__kind",
        "block__job__version__number",
        "text",
        "start",
        "end",
    )
    items = {item["pk"]: item for item in selected}
    seen = []
    for pk in ranking:
        row = items.get(pk)
        if not row:
            continue
        if any(
            other["block_id"] == row["block_id"]
            and row["start"] < other["end"]
            and other["start"] < row["end"]
            for other in seen
        ):
            continue
        seen.append(row)
        position = row["block__position"]
        page = position if row["block__job__version__kind"] == "pdf" else (position - 1) // 40 + 1
        url = reverse("documents:detail", args=[row["block__job_id"]])
        yield Hit(
            row["caption"],
            row["block__locator"],
            row["block__job__version__number"],
            f"{url}?page={page}#block-{position}",
            row["text"],
            pk in words,
            pk in vectors,
        )
        if len(seen) == 5:
            break


def search(user, query):
    codes, words = analyze(query)
    allowed = visible(user)
    scope = Passage.objects.filter(profile=PROFILE, block__job_id__in=allowed)
    if codes:
        scope = scope.filter(codes__contains=codes)
    notices = []
    if missing_passages().filter(job_id__in=allowed).exists():
        notices.append("Индексация продолжается. Часть текста появится позднее.")
    if not scope.exists():
        return [], notices
    try:
        vector = encoder.embed([query], "query")[0]
    except encoder.Offline:
        vector = None
        notices.append("Поиск по смыслу недоступен. Использованы слова и обозначения.")
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '4s'")
        lexical_available = True
        try:
            with transaction.atomic():
                by_word = lexical(scope, words, codes)
        except DatabaseError:
            if vector is None:
                raise
            lexical_available = False
            by_word = []
            notices.append("Поиск по словам недоступен. Показаны результаты по смыслу.")
        by_vector = []
        if vector is not None:
            try:
                with transaction.atomic():
                    by_vector = semantic(scope, vector)
                    if missing_vectors().filter(block__job_id__in=allowed).exists():
                        notices.append(
                            "Смысловой индекс ещё строится. Поиск по словам уже доступен."
                        )
            except DatabaseError:
                if not lexical_available:
                    raise
                by_vector = []
                notices.append("Поиск по смыслу недоступен. Выполнен поиск по словам.")
        return list(hits(scope, by_word, by_vector)), notices
