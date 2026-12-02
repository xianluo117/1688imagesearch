"""Tests for unified global periodic test URL configuration and probing."""
from __future__ import annotations

import asyncio
from contextlib import closing
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
TESTS = ROOT / "tests"
for path in (SRC, TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from api.app import create_app
from api.config import ConfigurationError, Settings
import test_sku_api as fixtures

HEADERS = {"X-API-Key": fixtures.SEARCH_KEY}
SAMPLE_URL = "https://detail.1688.com/offer/844536936070.html"
OTHER_URL = "https://detail.1688.com/offer/998877665544.html"


def _base_settings(db_path: Path, **overrides) -> Settings:
    kwargs = dict(
        cookie_upload_api_key=fixtures.UPLOAD_KEY,
        search_api_key=fixtures.SEARCH_KEY,
        cookie_encryption_key=Fernet.generate_key().decode("ascii"),
        database_path=db_path,
    )
    kwargs.update(overrides)
    return Settings(**kwargs)


def _scheduling_payload(**overrides) -> dict:
    payload = {
        "global_worker_count": 1,
        "account_max_concurrency": 4,
        "request_interval_min_seconds": 2.0,
        "request_interval_max_seconds": 4.0,
        "account_request_interval_min_seconds": 2.0,
        "account_request_interval_max_seconds": 4.0,
    }
    payload.update(overrides)
    return payload


class PeriodicTestUrlConfigTests(unittest.TestCase):
    def test_settings_periodic_test_url_validation_and_normalization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.db"
            s_empty = _base_settings(db_path, periodic_test_url="   ")
            self.assertEqual(s_empty.periodic_test_url, "")

            s_norm = _base_settings(db_path, periodic_test_url=" http://detail.1688.com/offer/844536936070.html?foo=1 ")
            self.assertEqual(s_norm.periodic_test_url, SAMPLE_URL)

            with self.assertRaises(ConfigurationError):
                _base_settings(db_path, periodic_test_url="https://example.com/bad")


class UnifiedPeriodicTestUrlApiTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ProductSkuApiTests.asyncSetUp
    asyncTearDown = fixtures.ProductSkuApiTests.asyncTearDown

    async def _add_account(self, account_id: str) -> None:
        await self.app.state.cookie_store.save(
            {"cookies": [
                {"name": name, "value": fixtures.SECRET, "domain": ".1688.com", "path": "/"}
                for name in ("cookie1", "_m_h5_tk", "_m_h5_tk_enc")
            ]},
            account_id=account_id,
            display_name=account_id,
        )

    async def test_settings_api_manages_unified_periodic_test_url_and_persists(self) -> None:
        import httpx

        resp = await self.client.get("/api/v1/settings", headers=HEADERS)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["periodic_test_url"], "")

        bad = await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(periodic_test_url="https://example.com/not-1688"),
        )
        self.assertEqual(bad.status_code, 422)

        saved = await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(periodic_test_url="http://detail.1688.com/offer/844536936070.html?x=1"),
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["periodic_test_url"], SAMPLE_URL)
        self.assertEqual(self.app.state.periodic_test_service.settings.periodic_test_url, SAMPLE_URL)

        # Omitting periodic_test_url keeps the configured unified URL intact.
        kept = await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(global_worker_count=2),
        )
        self.assertEqual(kept.status_code, 200)
        self.assertEqual(kept.json()["periodic_test_url"], SAMPLE_URL)

        # Restarting the app reloads the unified URL from SQLite runtime_settings.
        await self.lifespan.__aexit__(None, None, None)
        self.app = create_app(self.settings)
        self.lifespan = self.app.router.lifespan_context(self.app)
        await self.lifespan.__aenter__()
        await self.client.aclose()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://testserver")

        reloaded = await self.client.get("/api/v1/settings", headers=HEADERS)
        self.assertEqual(reloaded.status_code, 200)
        self.assertEqual(reloaded.json()["periodic_test_url"], SAMPLE_URL)

        accounts_resp = await self.client.get("/api/v1/accounts", headers=HEADERS)
        self.assertEqual(accounts_resp.status_code, 200)
        self.assertEqual(accounts_resp.json()["periodic_test_url"], SAMPLE_URL)

        cleared = await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(periodic_test_url=""),
        )
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json()["periodic_test_url"], "")

    async def test_per_account_periodic_toggle_uses_unified_url_and_no_per_account_url(self) -> None:
        await self._add_account("acc_1")
        await self._add_account("acc_2")

        # Cannot enable before unified periodic_test_url is configured.
        missing_url = await self.client.put(
            "/api/v1/accounts/acc_1/periodic-test",
            headers=HEADERS,
            json={"enabled": True},
        )
        self.assertEqual(missing_url.status_code, 422)

        # Per-account product_url payload is rejected.
        rejected = await self.client.put(
            "/api/v1/accounts/acc_1/periodic-test",
            headers=HEADERS,
            json={"enabled": True, "product_url": SAMPLE_URL},
        )
        self.assertEqual(rejected.status_code, 422)

        # Configure unified URL once, then enable multiple accounts without any URL.
        await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(periodic_test_url=SAMPLE_URL),
        )
        for account_id in ("acc_1", "acc_2"):
            r = await self.client.put(
                f"/api/v1/accounts/{account_id}/periodic-test",
                headers=HEADERS,
                json={"enabled": True},
            )
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["periodic_test_enabled"], 1)
            self.assertNotIn("periodic_test_url", r.json())

        # Stopping works even after clearing the unified URL.
        await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(periodic_test_url=""),
        )
        stopped = await self.client.put(
            "/api/v1/accounts/acc_1/periodic-test",
            headers=HEADERS,
            json={"enabled": False},
        )
        self.assertEqual(stopped.status_code, 200)
        self.assertEqual(stopped.json()["periodic_test_enabled"], 0)

    async def test_periodic_service_probes_with_unified_url_only_when_configured(self) -> None:
        await self._add_account("acc_probe")
        await self.app.state.database.pause_account("acc_probe", "rate_limited")
        await self.app.state.database.set_account_periodic_test("acc_probe", True)

        service = self.app.state.periodic_test_service
        with patch("api.account_periodic_test.test_account_product", new=AsyncMock(return_value={"success": True})) as probe:
            await service.scan()
            probe.assert_not_called()

            await self.client.put(
                "/api/v1/settings",
                headers=HEADERS,
                json=_scheduling_payload(periodic_test_url=OTHER_URL),
            )
            await service.scan()
            await asyncio.gather(*service._tasks.values())
            probe.assert_awaited_once()
            self.assertEqual(probe.await_args.args[3], OTHER_URL)

        state = await self.app.state.database.get_account_state("acc_probe")
        self.assertEqual(state["state"], "normal")

    async def test_legacy_account_periodic_url_migrates_once_when_runtime_settings_unset(self) -> None:
        import httpx

        await self._add_account("acc_legacy")
        # Simulate legacy DB row with per-account periodic_test_url and no periodic_test_url in runtime_settings.
        await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(),
        )
        await self.lifespan.__aexit__(None, None, None)

        with closing(sqlite3.connect(self.settings.database_path)) as conn:
            conn.execute(
                "UPDATE accounts SET periodic_test_enabled=1, periodic_test_url=? WHERE account_id='acc_legacy'",
                (SAMPLE_URL,),
            )
            conn.execute(
                "UPDATE runtime_settings SET values_json=?",
                ('{"global_worker_count": 1, "account_max_concurrency": 4, "request_interval_min_seconds": 2.0, "request_interval_max_seconds": 4.0, "account_request_interval_min_seconds": 2.0, "account_request_interval_max_seconds": 4.0}',),
            )
            conn.commit()

        self.app = create_app(self.settings)
        self.lifespan = self.app.router.lifespan_context(self.app)
        await self.lifespan.__aenter__()
        await self.client.aclose()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://testserver")

        migrated = await self.client.get("/api/v1/settings", headers=HEADERS)
        self.assertEqual(migrated.status_code, 200)
        self.assertEqual(migrated.json()["periodic_test_url"], SAMPLE_URL)

        # Explicitly clearing unified URL persists "" and does not re-migrate from legacy column.
        await self.client.put(
            "/api/v1/settings",
            headers=HEADERS,
            json=_scheduling_payload(periodic_test_url=""),
        )
        await self.lifespan.__aexit__(None, None, None)
        self.app = create_app(self.settings)
        self.lifespan = self.app.router.lifespan_context(self.app)
        await self.lifespan.__aenter__()
        await self.client.aclose()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://testserver")

        after_clear = await self.client.get("/api/v1/settings", headers=HEADERS)
        self.assertEqual(after_clear.json()["periodic_test_url"], "")


if __name__ == "__main__":
    unittest.main()
