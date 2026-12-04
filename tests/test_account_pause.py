"""Manual per-account pause/resume from the operator page."""
from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import test_sku_api as fixtures
from test_periodic_test_url import HEADERS, OTHER_URL, _scheduling_payload

COOKIES = {"cookies": [{"name": n, "value": fixtures.SECRET, "domain": ".1688.com", "path": "/"}
                       for n in ("cookie1", "_m_h5_tk", "_m_h5_tk_enc")]}


class ManualPauseTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = fixtures.ProductSkuApiTests.asyncTearDown

    async def asyncSetUp(self) -> None:
        await fixtures.ProductSkuApiTests.asyncSetUp(self)
        await self.app.state.cookie_store.save(COOKIES, account_id="acc", display_name="acc")
        self.db = self.app.state.database

    async def _post(self, action, account="acc", headers=HEADERS):
        return await self.client.post(f"/api/v1/accounts/{account}/{action}", headers=headers)

    async def test_pause_and_resume_round_trip(self) -> None:
        paused = await self._post("pause")
        self.assertEqual(paused.status_code, 200)
        self.assertEqual((paused.json()["state"], paused.json()["reason"]), ("paused", "MANUAL"))
        listed = (await self.client.get("/api/v1/accounts", headers=HEADERS)).json()["accounts"]
        self.assertEqual(listed[0]["state"], "paused")

        resumed = await self._post("resume")
        self.assertEqual(resumed.status_code, 200)
        self.assertEqual((resumed.json()["state"], resumed.json()["reason"]), ("normal", None))

    async def test_resume_clears_protection_pause_and_cooldown(self) -> None:
        await self.db.pause_account("acc", "RISK_CONTROL")
        self.assertEqual((await self._post("resume")).json()["state"], "normal")
        await self.db.cooldown_account("acc", "rate_limited", 9e12)
        self.assertEqual((await self._post("resume")).json()["state"], "normal")

    async def test_manual_pause_is_not_overridden_or_probed(self) -> None:
        await self._post("pause")
        await self.db.pause_account("acc", "RISK_CONTROL")  # protection signal must not rewrite it
        self.assertEqual((await self.db.get_account_state("acc"))["reason"], "MANUAL")
        await self.app.state.cookie_store.save(COOKIES, account_id="acc", display_name="acc", confirmed_login=True)
        self.assertEqual((await self.db.get_account_state("acc"))["state"], "paused")

        await self.client.put("/api/v1/settings", headers=HEADERS,
                              json=_scheduling_payload(periodic_test_url=OTHER_URL))
        await self.db.set_account_periodic_test("acc", True)
        service = self.app.state.periodic_test_service
        with patch("api.account_periodic_test.test_account_product",
                   new=AsyncMock(return_value={"success": True})) as probe:
            await service.scan()
            await asyncio.gather(*service._tasks.values())
            probe.assert_not_called()
        self.assertEqual((await self.db.get_account_state("acc"))["state"], "paused")
        self.assertFalse(await self.db.recover_product_test(await self.db.get_account_state("acc")))
        self.assertEqual([e for e in await self.db.list_alert_events() if e["task_kind"] == "account"], [])

    async def test_errors_and_auth(self) -> None:
        self.assertEqual((await self._post("pause", "missing")).status_code, 404)
        self.assertEqual((await self._post("resume", "missing")).status_code, 404)
        self.assertEqual((await self._post("pause", headers={})).status_code, 401)


if __name__ == "__main__":
    unittest.main()
