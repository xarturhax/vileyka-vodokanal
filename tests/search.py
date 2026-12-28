"""Checks run with separate staff and worker accounts on the throwaway cluster."""

import os
import unittest
from unittest.mock import patch

import django
import numpy as np
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, IntegrityError, ProgrammingError, connection
from django.test import Client

if os.environ.get("VK_TEST") != "1" or settings.OWNER_MODE:
    raise RuntimeError("Use scripts/check.py on an isolated cluster.")
django.setup()

from accounts.models import User  # noqa: E402
from assistant import encoder, indexing, retrieval  # noqa: E402
from assistant.models import Embedding, Passage  # noqa: E402
from assistant.text import analyze, segments  # noqa: E402
from documents.processing import process_one  # noqa: E402
from documents.storage import store_upload  # noqa: E402
from scripts.search_examples import EXAMPLES  # noqa: E402


def vectors(texts, kind):
    rows = np.zeros((len(texts), 384), dtype=np.float32)
    for i, text in enumerate(texts):
        rows[i, 0 if ("вентиль" in text or "арматуры" in text) else 1] = 1
    return rows


class Fixtures(unittest.TestCase):
    def test_examples(self):
        owner = User.objects.get(username="testperson")

        def upload(name, text, document=None, user=owner):
            return store_upload(user, SimpleUploadedFile(name, text.encode()), document)[0]

        old = upload("Старая версия.txt", "КНС-3. Устаревший фрагмент.")
        for name, text in EXAMPLES.items():
            upload(name, text, old.document_id if name == "Осмотр.txt" else None)
        upload(
            "Локаторы.txt", "".join(f"Строка {n}\n" for n in range(40)) + "КНС-411. Архив <script>."
        )
        upload(
            "Чужая тайна.txt",
            "КНС-3. Чужая тайна. Замена арматуры.",
            user=User.objects.get(username="second"),
        )


class Index(unittest.TestCase):
    def test_build(self):
        while process_one():
            pass
        while indexing.index_batch():
            pass
        self.assertTrue(Passage.objects.filter(codes__contains=["кнс3"]).exists())
        self.assertFalse(Embedding.objects.exists())
        with patch("assistant.encoder.embed", side_effect=vectors):
            while indexing.index_batch():
                pass
            self.assertFalse(indexing.index_batch())
        self.assertEqual(Passage.objects.count(), Embedding.objects.count())
        with self.assertRaises(IntegrityError):
            Embedding.objects.create(
                passage=Passage.objects.first(), fingerprint="zero", value=np.zeros(384)
            )
        with self.assertRaises(ProgrammingError):
            Passage.objects.update(text="rewrite")


class Search(unittest.TestCase):
    def setUp(self):
        self.user = User.objects.get(username="testperson")
        self.client = Client(HTTP_HOST="staff.localhost")
        self.client.force_login(self.user)
        self.url = "/documents/search/"

    def ask(self, text):
        response = self.client.post(self.url, {"q": text})
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_codes(self):
        for query, present, absent in [
            ("КНС 3", "КНС‑3", "КНС-30"),
            ("кнс-03", "КНС-03", "КНС‑3"),
            ("DN200", "DN 200", "DN2000"),
            ("DN\u00a0200", "DN 200", "DN2000"),
            ("Ду 200", "Ду 200", "DN 200"),
            ("7.5 кВт", "7,5 кВт", "75 кВт"),
            ("ГОСТ 123.4-2025", "Осмотр.txt", "Сравнение.txt"),
        ]:
            with self.subTest(query=query), patch("assistant.encoder.embed", side_effect=vectors):
                response = self.ask(query)
                self.assertIn(present, response)
                self.assertNotIn(absent, response)
                self.assertNotIn("Чужая тайна", response)
                self.assertNotIn("Устаревший", response)
        with patch("assistant.encoder.embed") as model:
            self.assertIn("Совпадений пока нет", self.ask("КНС-3 DN2000"))
            model.assert_not_called()

    def test_language_and_offline(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT lexemes FROM ts_debug('russian','насосной') WHERE alias='word'")
            self.assertIsNotNone(cursor.fetchone())
        text = self.ask("насосная станция")
        self.assertIn("Плановый осмотр", text)
        self.assertIn("по смыслу недоступен", text)
        self.assertIn("Вілейка.", self.ask("калодзежа"))
        self.assertIn("Совпадений пока нет", self.ask("несуществующийтермин"))

    def test_combination_and_fallback(self):
        self.assertEqual(retrieval.rrf([3, 5, 1], [1, 5, 3]), [1, 3, 5])
        with patch("assistant.encoder.embed", side_effect=vectors):
            self.assertIn("По тексту и смыслу", self.ask("арматуры"))
            self.assertIn("повреждённой", self.ask("вентиль"))
            with patch("assistant.retrieval.lexical", side_effect=DatabaseError):
                self.assertIn("повреждённой", self.ask("вентиль"))
            with patch("assistant.retrieval.semantic", side_effect=DatabaseError):
                self.assertIn("повреждённой", self.ask("арматуры"))

    def test_index_failure_is_not_an_empty_answer(self):
        with patch("assistant.retrieval.lexical", side_effect=DatabaseError):
            result = self.client.post(self.url, {"q": "осмотр"})
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("Совпадений пока нет", result.content.decode())

    def test_partial_index(self):
        with (
            patch.object(encoder, "FINGERPRINT", "unbuilt"),
            patch("assistant.encoder.embed", side_effect=vectors),
        ):
            result = self.ask("осмотр")
            self.assertIn("индекс ещё строится", result)
            self.assertIn("Плановый осмотр", result)
            self.assertNotIn("По тексту и смыслу", result)

    def test_links_and_bounds(self):
        text = self.ask("КНС-411")
        self.assertIn("?page=2#block-41", text)
        self.assertIn("&lt;script&gt;", text)
        href = retrieval.search(self.user, "КНС-411")[0][0].url
        self.assertIn('id="block-41"', self.client.get(href.split("#")[0]).content.decode())
        for query in ["", " " * 3, "-" * 8, "ф" * 201]:
            self.assertEqual(self.client.post(self.url, {"q": query}).status_code, 400)

    def test_roles(self):
        guest = Client(HTTP_HOST="staff.localhost", enforce_csrf_checks=True)
        self.assertEqual(guest.get(self.url).status_code, 302)
        guest.force_login(self.user)
        self.assertEqual(guest.post(self.url, {"q": "КНС-3"}).status_code, 403)
        self.client.force_login(User.objects.get(username="operator"))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        with self.assertRaises(ProgrammingError):
            Embedding.objects.all().delete()

    def test_segments(self):
        text = "x" * 1044 + " DN2000 " + "z" * 1200
        chunks = list(segments(text))
        self.assertEqual(chunks[-1][1], len(text))
        self.assertTrue(any("dn2000" in codes for *_, codes in chunks))
        self.assertFalse(any("dn200" in codes for *_, codes in chunks))
        self.assertEqual(analyze("КНС‑3 DN200 7,5 кВт")[0], ["7.5квт", "dn200", "кнс3"])


class LocalModel(unittest.TestCase):
    def test_multilingual_e5(self):
        values = encoder.embed(
            ["Температура воды измеряется в резервуаре", "Поставка канцелярских товаров"], "passage"
        )
        query = encoder.embed(["где меряют нагрев жидкости"], "query")[0]
        self.assertEqual(values.shape, (2, 384))
        self.assertTrue(np.allclose(np.linalg.norm(values, axis=1), 1))
        self.assertGreater(values[0] @ query, values[1] @ query)
        self.assertGreaterEqual(values[0] @ query, 0.84)
        self.assertEqual(encoder.embed(["тест " * 900], "passage").shape, (1, 384))
