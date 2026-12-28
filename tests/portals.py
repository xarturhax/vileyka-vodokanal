"""Black-box Django and SQL checks executed with actual web credentials."""

import os
import unittest

import django
import psycopg
from django.apps import apps
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.test import Client
from django.urls import Resolver404, resolve

if os.environ.get("VK_TEST") != "1" or settings.OWNER_MODE:
    raise RuntimeError("Use python scripts/check.py to create disposable databases.")
django.setup()

STAFF = settings.PORTAL == "staff"
OTHER = "public" if STAFF else "staff"
PASSWORD = f"Demo-{settings.PORTAL}-4712!"


class PortalTests(unittest.TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST=f"{settings.PORTAL}.localhost")

    def sign_in(self, username="testperson", password=PASSWORD):
        self.assertEqual(self.client.get("/login/").status_code, 200)
        return self.client.post(
            "/login/",
            {
                "username": username,
                "password": password,
                "csrfmiddlewaretoken": self.client.cookies[settings.CSRF_COOKIE_NAME].value,
            },
        )

    def test_session_and_csrf(self):
        self.assertEqual(self.client.post("/login/").status_code, 403)
        self.assertEqual(self.sign_in().status_code, 302)
        name = f"vk_{settings.PORTAL}_session"
        cookie = self.client.cookies[name]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertFalse(cookie["domain"])
        self.assertEqual(settings.CSRF_COOKIE_NAME, f"vk_{settings.PORTAL}_csrf")
        self.assertNotIn(f"vk_{OTHER}_session", self.client.cookies)
        private = "/" if STAFF else "/account/"
        response = self.client.get(private)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertIn(b"testperson", response.content)
        self.assertNotIn(b"inactive", response.content)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/").status_code, 403)
        old_id = cookie.value
        token = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertEqual(
            self.client.post("/logout/", {"csrfmiddlewaretoken": token}).status_code, 302
        )
        self.client.cookies[name] = old_id
        self.assertEqual(self.client.get(private).status_code, 302)

    def test_profile_and_routes(self):
        self.assertEqual(self.client.get("/", HTTP_HOST=f"{OTHER}.localhost").status_code, 400)
        self.assertEqual(self.client.get("/?profile=staff").status_code, 302 if STAFF else 200)
        self.assertEqual(apps.is_installed("django.contrib.admin"), STAFF)
        self.assertNotIn(f"{OTHER}_portal", settings.INSTALLED_APPS)
        if STAFF:
            self.sign_in()
            self.assertEqual(self.client.get("/admin/login/").status_code, 403)
            self.assertEqual(self.client.get("/admin/").status_code, 302)
            self.assertEqual(self.client.get("/account/").status_code, 404)
        else:
            self.assertEqual(self.client.get("/account/").status_code, 302)
            for url in (
                "/admin/",
                "/admin/login/",
                "/admin/accounts/user/",
                "/documents/",
                "/documents/search/",
                "/jobs/12345678-0000-0000-0000-000000000000/",
                "/staff/",
                "/map",
                "/assets/1",
            ):
                with self.assertRaises(Resolver404):
                    resolve(url)
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_workspace_routes(self):
        for url in ("/objects/", "/works/", "/works/?view=history"):
            self.assertEqual(self.client.get(url).status_code, 302 if STAFF else 404)
        if not STAFF:
            self.assertEqual(self.client.get("/static/contour/workspace.js").status_code, 404)
            return
        self.sign_in()
        for url, title in (
            ("/", "Карта сети"),
            ("/objects/", "Реестр объектов"),
            ("/works/", "План работ"),
            ("/works/?view=history", "Результат"),
            ("/documents/", "Мои документы"),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            html = response.content.decode()
            self.assertIn(title, html)
            self.assertIn('id="assistant"', html)
            self.assertIn('aria-current="page"', html)
            self.assertNotIn("Задать вопрос", html)
        self.sign_in("unassigned")
        self.assertEqual(self.client.get("/objects/").status_code, 403)

    def test_resident_navigation(self):
        for url, title in (("/services/", "Каталог услуг"), ("/notices/", "Объявления о работах")):
            response = self.client.get(url)
            if STAFF:
                self.assertEqual(response.status_code, 404)
                continue
            self.assertEqual(response.status_code, 200)
            html = response.content.decode()
            self.assertIn(title, html)
            self.assertIn('id="site-search"', html)
            self.assertIn("Задать вопрос", html)
            self.assertNotIn("/documents/", html)
        if not STAFF:
            html = self.client.get("/").content.decode()
            self.assertIn('id="street"', html)
            self.assertNotIn('name="street"', html)
            self.sign_in()
            self.assertIn("Личный кабинет", self.client.get("/account/").content.decode())

    def test_directory_boundary(self):
        if not STAFF:
            self.sign_in()
            self.assertEqual(self.client.get("/admin/").status_code, 404)
            self.assertEqual(self.client.get("/static/admin/css/base.css").status_code, 404)
            self.assertEqual(self.client.get("/static/contour/directory.css").status_code, 404)
            return
        self.sign_in("operator")
        self.assertEqual(self.client.get("/").url, "/admin/")
        directory = self.client.get("/admin/")
        self.assertEqual(directory.status_code, 200)
        self.assertIn(b"contour/directory.css", directory.content)
        stylesheet = self.client.get("/static/contour/directory.css")
        self.addCleanup(stylesheet.close)
        self.assertEqual(stylesheet.status_code, 200)
        self.assertEqual(self.client.get("/admin/accounts/user/").status_code, 200)
        self.assertEqual(self.client.get("/admin/accounts/user/add/").status_code, 403)
        self.assertEqual(self.client.get("/admin/password_change/").status_code, 403)

    def test_wrong_password_inactive_and_unassigned(self):
        self.assertEqual(self.sign_in(password=f"Demo-{OTHER}-4712!").status_code, 200)
        self.assertEqual(self.sign_in("inactive").status_code, 200)
        self.assertNotIn(settings.SESSION_COOKIE_NAME, self.client.cookies)
        self.sign_in("unassigned")
        self.assertEqual(self.client.get("/" if STAFF else "/account/").status_code, 403)

    def test_login_budget(self):
        for _ in range(10):
            self.assertEqual(self.sign_in(password="wrong").status_code, 200)
        self.assertEqual(self.sign_in().status_code, 429)

    def test_database_boundary(self):
        db, other = ("core", "citizens") if STAFF else ("citizens", "core")
        role = f"{settings.PORTAL}_web"
        self.assertNotIn("OWNER_PASSWORD", os.environ)
        self.assertNotIn("POSTGRES_PASSWORD", os.environ)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_user")
            self.assertEqual(cursor.fetchone(), (db, role))
            cursor.execute("""
                SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls,
                       has_database_privilege(current_user, current_database(), 'TEMP'),
                       has_schema_privilege(current_user, 'public', 'CREATE'),
                       has_table_privilege('django_migrations', 'UPDATE'),
                       has_column_privilege('accounts_user','is_superuser','UPDATE'),
                       has_table_privilege('accounts_user_groups','INSERT')
                FROM pg_roles WHERE rolname = current_user
            """)
            self.assertEqual(cursor.fetchone(), (False,) * 9)
            cursor.execute("SELECT name FROM auth_group ORDER BY name")
            groups = {r[0] for r in cursor.fetchall()}
            expected = {"Сотрудники", "Администраторы"} if STAFF else {"Граждане"}
            self.assertEqual(groups, expected)
        with self.assertRaises(psycopg.OperationalError) as denied:
            psycopg.connect(host="db", dbname=other, user=role, password=os.environ["WEB_PASSWORD"])
        self.assertIn("permission denied for database", str(denied.exception))
        with self.assertRaises(django.db.utils.ProgrammingError):
            with connection.cursor() as cursor:
                cursor.execute("CREATE TABLE forbidden (id integer)")
