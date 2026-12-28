from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models
from django.db.models.lookups import GreaterThan
from pgvector.django import VectorField

from documents.models import Block


class Passage(models.Model):
    block = models.ForeignKey(Block, on_delete=models.CASCADE, related_name="passages")
    profile = models.CharField(max_length=32)
    start = models.PositiveIntegerField()
    end = models.PositiveIntegerField()
    text = models.TextField()
    caption = models.CharField(max_length=255)
    codes = ArrayField(models.TextField(), default=list)
    terms = models.GeneratedField(
        expression=(
            SearchVector("caption", config="russian", weight="A")
            + SearchVector("text", config="russian", weight="B")
            + SearchVector("text", config="simple", weight="C")
        ),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["block", "profile", "start"], name="passage_offset"),
            models.CheckConstraint(
                condition=models.Q(end__gt=models.F("start")), name="passage_span"
            ),
        ]
        indexes = [GinIndex(fields=["terms"]), GinIndex(fields=["codes"])]

    def __str__(self):
        return f"{self.block_id}/{self.start}"


class Embedding(models.Model):
    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="vectors")
    fingerprint = models.CharField(max_length=64)
    value = VectorField(dimensions=384)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["passage", "fingerprint"], name="vector_per_profile"),
            models.CheckConstraint(
                condition=GreaterThan(
                    models.Func("value", function="vector_norm", output_field=models.FloatField()),
                    0.0,
                ),
                name="nonzero_vector",
            ),
        ]

    def __str__(self):
        return f"{self.passage_id}/{self.fingerprint}"
