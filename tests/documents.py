"""Run in three phases with the actual staff and worker DB roles."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import django
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import ProgrammingError, connection, connections
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

if os.environ.get("VK_TEST") != "1" or settings.OWNER_MODE:
    raise RuntimeError("Run scripts/check.py on an isolated cluster.")
django.setup()

from accounts.models import User  # noqa: E402
from documents.models import Job, Version  # noqa: E402
from documents.processing import claim, finish, parse, process_one  # noqa: E402
from documents.storage import store_upload  # noqa: E402

TEXT = "Вілейка\n\nВода <script>alert(1)</script>".encode()


def docx(external=False):
    data = BytesIO()
    with ZipFile(data, "w", ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<Types><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<Relationships><Relationship Target="word/document.xml"/></Relationships>',
        )
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p/><w:p><w:r><w:t>Проверка</w:t></w:r></w:p></w:body></w:document>',
        )
        if external:
            z.writestr(
                "word/_rels/document.xml.rels",
                '<Relationships><Relationship TargetMode="External" Target="https://example.invalid/"/></Relationships>',
            )
    return data.getvalue()


def pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(150, 150)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    cmap = DecodedStreamObject()
    cmap.set_data(b"begincmap\n1 beginbfchar\n<58> <0416>\nendbfchar\nendcmap")
    font[NameObject("/ToUnicode")] = writer._add_object(cmap.flate_encode())
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 10 Tf 10 20 Td (Synthetic X) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream.flate_encode())
    writer.add_blank_page(150, 150)
    data = BytesIO()
    writer.write(data)
    return data.getvalue()


class Employee(unittest.TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="staff.localhost")
        self.user = User.objects.get(username="testperson")
        self.client.force_login(self.user)

    def upload(self, name, data, url="/documents/"):
        return self.client.post(url, {"file": SimpleUploadedFile(name, data)})


class Upload(Employee):
    def test_archive(self):
        self.assertContainsText(self.client.get("/documents/"), "Пока нет")
        for name, data in [
            ("Учебный.txt", TEXT),
            ("Форма.docx", docx()),
            ("Скан.pdf", pdf()),
            ("Ошибка.pdf", b"%PDF-broken"),
            ("Ссылка.docx", docx(True)),
            ("Нет.txt", b"missing"),
            ("Бинарный.txt", b"\x00bad"),
        ]:
            result = self.upload(name, data)
            self.assertEqual(result.status_code, 302)
            self.assertContainsText(self.client.get(result.url), "В очереди")
            self.assertEqual(self.client.get(result.url + "download/").status_code, 404)
        item = Version.objects.get(filename="Учебный.txt")
        self.assertEqual(
            self.upload("Копия.txt", TEXT).url, reverse("documents:detail", args=[item.pk])
        )
        url = reverse("documents:revision", args=[item.document_id])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.upload("Исправление.txt", b"revision", url).status_code, 302)
        self.assertEqual(item.document.versions.count(), 2)
        self.assertContainsText(self.client.get("/documents/"), "Версия 2")
        missing = Version.objects.get(filename="Нет.txt")
        (settings.ORIGINALS / missing.id.hex).unlink()

    def assertContainsText(self, response, fragment):
        self.assertEqual(response.status_code, 200)
        self.assertIn(fragment, response.content.decode())

    def test_json(self):
        def send():
            return self.client.post(
                "/documents/",
                {"file": SimpleUploadedFile("API.txt", b"api")},
                HTTP_ACCEPT="application/json",
            )

        created = send()
        self.assertEqual(created.status_code, 202)
        self.assertEqual(self.client.get(created["Location"]).json()["status"], "queued")
        self.assertEqual(send().status_code, 200)
        self.client.force_login(User.objects.get(username="second"))
        self.assertEqual(self.client.get(created["Location"]).status_code, 404)

    def test_cannot_bypass_quarantine(self):
        from django.db import transaction

        from documents.models import Document

        with self.assertRaises(ProgrammingError), transaction.atomic():
            doc = Document.objects.create(owner=self.user, title="test")
            version = Version.objects.create(
                document=doc, number=1, filename="x.txt", kind="txt", size=1, digest="0" * 64
            )
            Job.objects.create(version=version, state="ready")

    def test_write_failure(self):
        count = Version.objects.count()
        with patch("documents.storage.os.fsync", side_effect=OSError):
            result = self.upload("failure.txt", b"disk")
        self.assertEqual(result.status_code, 400)
        self.assertEqual(Version.objects.count(), count)

    def test_denials(self):
        self.assertEqual(Client(HTTP_HOST="staff.localhost").get("/documents/").status_code, 302)
        safe = Client(HTTP_HOST="staff.localhost", enforce_csrf_checks=True)
        safe.force_login(self.user)
        self.assertEqual(safe.post("/documents/", {}).status_code, 403)
        for name, data in [
            ("bad.pdf", b"txt"),
            ("empty.txt", b""),
            ("run.exe", b"cmd"),
            ("a.txt", b"a" * (10 * 1024 * 1024 + 1)),
        ]:
            self.assertEqual(self.upload(name, data).status_code, 400)
        self.client.force_login(User.objects.get(username="operator"))
        self.assertEqual(self.client.get("/documents/").status_code, 403)
        with self.assertRaises(ProgrammingError):
            Job.objects.update(state="ready")

    def test_parallel_duplicates(self):
        def send(i):
            try:
                return store_upload(self.user, SimpleUploadedFile(f"copy{i}.txt", b"same"))[0].pk
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(len(set(pool.map(send, range(2)))), 1)


class Worker(unittest.TestCase):
    def test_boundary(self):
        self.assertNotIn("WEB_PASSWORD", os.environ)
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_user,has_database_privilege(current_user,'citizens','CONNECT')"
            )
            self.assertEqual(cursor.fetchone(), ("worker", False))
        for query in [User.objects.all(), Version.objects.all()]:
            with self.assertRaises(ProgrammingError):
                list(query)
        with self.assertRaises(OSError):
            (settings.ORIGINALS / "test").touch()

    def test_sandbox(self):
        import subprocess
        import sys

        probe = """
import socket
from documents.parser import restrict
restrict()
try:
    open('/etc/hosts')
except PermissionError:
    pass
else:
    raise RuntimeError('filesystem allowed')
try:
    socket.socket()
except PermissionError:
    pass
else:
    raise RuntimeError('network allowed')
"""
        subprocess.run([sys.executable, "-B", "-c", probe], check=True, env={})

    def test_limits(self):
        self.assertEqual(parse("txt", b"x" * 1000001)[0], "limit")
        self.assertEqual(parse("docx", b"bad")[0], "invalid")
        archive = BytesIO()
        with ZipFile(archive, "w") as file:
            for i in range(513):
                file.writestr(str(i), b"")
        self.assertEqual(parse("docx", archive.getvalue())[0], "limit")
        protected = PdfWriter()
        protected.add_blank_page(150, 150)
        protected.encrypt("synthetic")
        data = BytesIO()
        protected.write(data)
        self.assertEqual(parse("pdf", data.getvalue())[0], "restricted")
        self.assertEqual(parse("txt", b"\xff")[0], "invalid")

    def test_queue(self):
        old = claim()
        self.assertIsNotNone(old)
        Job.objects.filter(pk=old.pk).update(expires=timezone.now() - timedelta(seconds=1))
        self.assertFalse(finish(old, "invalid", []))
        with patch("documents.processing.parse", side_effect=OSError):
            self.assertTrue(process_one())
        call_command("process_documents", once=True)
        for _ in range(20):
            if not process_one():
                break
        self.assertFalse(finish(old, "invalid", []))
        self.assertFalse(Job.objects.filter(state__in=["queued", "running"]).exists())
        self.assertFalse(process_one())


class Preview(Employee):
    def test_read(self):
        for name, state, error in [
            ("Учебный.txt", "ready", ""),
            ("Форма.docx", "ready", ""),
            ("Скан.pdf", "partial", "empty"),
            ("Ошибка.pdf", "failed", "invalid"),
            ("Бинарный.txt", "failed", "invalid"),
            ("Ссылка.docx", "failed", "restricted"),
            ("Нет.txt", "failed", "integrity"),
        ]:
            with self.subTest(name=name):
                item = Version.objects.get(filename=name)
                self.assertEqual((item.job.state, item.job.error), (state, error))
                url = reverse("documents:detail", args=[item.pk])
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                body = response.content.decode()
                download = self.client.get(url + "download/")
                if state == "failed":
                    self.assertEqual(download.status_code, 404)
                    self.assertNotIn("Скачать оригинал", body)
                    continue
                self.assertEqual(download.status_code, 200)
                self.assertIn("attachment", download["Content-Disposition"])
                data = b"".join(download.streaming_content)
                if name.endswith(".txt"):
                    self.assertEqual(data, TEXT)
                    self.assertIn("Строка 3", body)
                    self.assertIn("&lt;script&gt;", body)
                    self.assertIn("Вілейка", body)
                elif name.endswith(".docx"):
                    self.assertIn("Абзац 2", body)
                    self.assertIn("Проверка", body)
                else:
                    self.assertIn("Synthetic Ж", body)
                    self.assertIn("Страница 2", self.client.get(url + "?page=2").content.decode())

    def test_ownership(self):
        item = Version.objects.get(filename="Учебный.txt")
        self.client.force_login(User.objects.get(username="second"))
        url = reverse("documents:detail", args=[item.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(url + "download/").status_code, 404)
        self.assertNotIn("Учебный", self.client.get("/documents/").content.decode())
        self.assertEqual(
            self.upload(
                "a.txt", TEXT, reverse("documents:revision", args=[item.document_id])
            ).status_code,
            404,
        )
        self.assertNotEqual(self.upload("same.txt", TEXT).url, url)

    def test_corruption(self):
        item = Version.objects.get(filename="Исправление.txt")
        self.assertTrue(item.job.readable)
        path = settings.ORIGINALS / item.id.hex
        path.chmod(0o600)
        path.write_bytes(b"modified")
        url = reverse("documents:download", args=[item.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
