"""Smoke and contract checks for the unified workspace frontend pages."""
from __future__ import annotations

import importlib.util
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from api.console_page import CONSOLE_PAGE
from api.keys_page import KEYS_PAGE
from api.queue_page import QUEUE_PAGE
from api.setting_page import SETTING_PAGE

HAS_HTTP_TEST_DEPS = all(
    importlib.util.find_spec(mod) is not None for mod in ("fastapi", "httpx")
)


class FrontendStaticContractTests(unittest.TestCase):
    PAGES = {
        "queue": ("/queue", QUEUE_PAGE),
        "console": ("/console", CONSOLE_PAGE),
        "setting": ("/setting", SETTING_PAGE),
        "keys": ("/keys", KEYS_PAGE),
    }

    def test_shared_navigation_and_active_link(self) -> None:
        for name, (href, html) in self.PAGES.items():
            with self.subTest(page=name):
                self.assertIn("<!doctype html>", html.lower())
                for target in ("/queue", "/console", "/setting", "/keys"):
                    self.assertIn(f'href="{target}"', html)
                self.assertIn(f'href="{href}" aria-current="page"', html)

    def test_hidden_attribute_beats_component_display(self) -> None:
        # .badge uses display:inline-flex; without this rule el.hidden=true has no effect.
        for name, (_, html) in self.PAGES.items():
            with self.subTest(page=name):
                self.assertIn("[hidden] { display: none !important; }", html)

    def test_unique_ids_and_valid_js_refs(self) -> None:
        for name, (_, html) in self.PAGES.items():
            with self.subTest(page=name):
                head_html = html.split("<script>")[0]
                ids = re.findall(r'\sid="([^"]+)"', head_html)
                duplicates = {item for item in ids if ids.count(item) > 1}
                self.assertEqual(duplicates, set())

                scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
                self.assertEqual(len(scripts), 1)
                referenced = set(re.findall(r"\$\('([^']+)'\)", scripts[0]))
                missing = referenced - set(ids)
                self.assertEqual(missing, set())


@unittest.skipUnless(HAS_HTTP_TEST_DEPS, "fastapi/httpx not installed in current python environment")
class FrontendRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_workspace_routes_serve_refactored_pages(self) -> None:
        import tempfile
        import httpx
        from cryptography.fernet import Fernet
        from api.app import create_app
        from api.config import Settings

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(
                Settings(
                    cookie_upload_api_key="upload-test-key-0123456789abcdef",
                    search_api_key="search-test-key-0123456789abcdef",
                    cookie_encryption_key=Fernet.generate_key().decode("ascii"),
                    database_path=Path(tmp) / "test.db",
                )
            )
            origin = "https://testserver"
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=origin
            ) as client:
                for route in ("/", "/queue", "/console", "/setting", "/keys"):
                    resp = await client.get(route)
                    self.assertEqual(resp.status_code, 303)
                    self.assertTrue(resp.headers["location"].startswith("/login?next="))
                    self.assertNotIn('id="wsNotice"', resp.text)

                form = await client.get("/keys", follow_redirects=True)
                self.assertEqual(form.status_code, 200)
                self.assertIn('type="password"', form.text)
                self.assertIn('method="post"', form.text)
                self.assertEqual(form.headers["cache-control"], "no-store")
                self.assertNotIn('id="wsNotice"', form.text)
                bad = await client.post("/login?next=/keys", headers={"Origin": origin}, data={"password": "wrong"})
                self.assertEqual(bad.status_code, 401)
                self.assertNotIn("set-cookie", bad.headers)
                password = {"password": app.state.settings.search_api_key}
                cross_site = await client.post("/login?next=/keys", headers={"Origin": "https://other.test"}, data=password)
                self.assertEqual(cross_site.status_code, 403)

                login = await client.post("/login?next=/keys", headers={"Origin": origin}, data=password)
                self.assertEqual(login.status_code, 303)
                self.assertEqual(login.headers["location"], "/keys")
                cookie = login.headers["set-cookie"]
                for attribute in ("HttpOnly", "Secure", "SameSite=strict"):
                    self.assertIn(attribute.lower(), cookie.lower())
                self.assertNotIn(password["password"], cookie)
                original_session = client.cookies.get("workspace_session")
                root = await client.get("/")
                self.assertEqual(root.headers["location"], "/queue")
                for route in ("/queue", "/console", "/setting", "/keys"):
                    resp = await client.get(route)
                    self.assertEqual(resp.status_code, 200)
                    self.assertEqual(resp.headers["cache-control"], "no-store")
                    self.assertIn('action="/logout"', resp.text)
                    self.assertNotIn('id="apiKeyInput"', resp.text)
                    self.assertNotIn("Workspace.initAuth", resp.text)
                    self.assertNotIn(password["password"], resp.text)

                self.assertEqual((await client.post("/logout", headers={"Origin": "https://other.test"})).status_code, 403)
                self.assertEqual((await client.get("/keys")).status_code, 200)
                logout = await client.post("/logout", headers={"Origin": origin})
                self.assertEqual(logout.headers["location"], "/login")
                self.assertEqual((await client.get("/keys")).status_code, 303)
                replay = await client.get("/keys", headers={"Cookie": f"workspace_session={original_session}"})
                self.assertEqual(replay.status_code, 303)
                unsafe_next = await client.post("/login?next=//other.test", headers={"Origin": origin}, data=password)
                self.assertEqual(unsafe_next.headers["location"], "/queue")


if __name__ == "__main__":
    unittest.main()
