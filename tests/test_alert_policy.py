"""Alert policy: delisted products finish without failure; accounts alert only after 2 failed periodic checks."""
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

from api.queue_store import sku_task_succeeded
import test_sku_api as fixtures
from test_periodic_test_url import HEADERS, OTHER_URL, _scheduling_payload

FAIL = {"success": False, "error": {"code": "access_restricted", "message": "captcha_required"}}
OFFLINE = {"success": False, "error": {"code": "source_not_applicable", "message": "product_offline"}}


class SkuOfflineStatusTests(unittest.TestCase):
    def test_offline_is_terminal_success(self) -> None:
        self.assertTrue(sku_task_succeeded({"status": "source_not_applicable", "reason": "product_offline", "skus": []}))
        self.assertFalse(sku_task_succeeded({"status": "source_not_applicable", "reason": "field_missing", "skus": []}))
        self.assertFalse(sku_task_succeeded({"status": "partial_success", "skus": []}))
        self.assertTrue(sku_task_succeeded({"status": "success", "skus": [{"id": 1}]}))


class PeriodicAlertTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = fixtures.ProductSkuApiTests.asyncTearDown

    async def _add_account(self, account_id: str) -> None:
        await self.app.state.cookie_store.save(
            {"cookies": [
                {"name": name, "value": fixtures.SECRET, "domain": ".1688.com", "path": "/"}
                for name in ("cookie1", "_m_h5_tk", "_m_h5_tk_enc")
            ]},
            account_id=account_id, display_name=account_id,
        )

    async def _events(self):
        # Events may already be claimed and "sent"/"failed" by the background sender; count them all.
        return [e for e in await self.app.state.database.list_alert_events() if e["task_kind"] == "account"]

    async def _scan(self, result):
        service = self.app.state.periodic_test_service
        with patch("api.account_periodic_test.test_account_product", new=AsyncMock(return_value=result)):
            await service.scan()
            await asyncio.gather(*service._tasks.values())

    async def asyncSetUp(self) -> None:
        await fixtures.ProductSkuApiTests.asyncSetUp(self)
        await self.client.put("/api/v1/settings", headers=HEADERS,
                              json=_scheduling_payload(periodic_test_url=OTHER_URL))
        await self._add_account("acc")
        await self.app.state.database.set_account_periodic_test("acc", True)

    async def test_pause_alone_does_not_alert(self) -> None:
        await self.app.state.database.pause_account("acc", "RISK_CONTROL")
        self.assertEqual(await self._events(), [])

    async def test_alert_after_second_failed_check_once_per_cycle(self) -> None:
        db = self.app.state.database
        await db.pause_account("acc", "RISK_CONTROL")
        await self._scan(FAIL)
        self.assertEqual(await self._events(), [])
        await self._scan(FAIL)
        events = await self._events()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["reason"], "acc:RISK_CONTROL")
        self.assertIn("连续 2 次", events[0]["message"])
        await self._scan(FAIL)
        await db.pause_account("acc", "LOGIN_REQUIRED")  # still paused: same cycle
        await self._scan(FAIL)
        self.assertEqual(len(await self._events()), 1)

        # Recovery resets the cycle: a later pause needs 2 more failures to alert again.
        await self._scan({"success": True})
        self.assertEqual((await db.get_account_state("acc"))["state"], "normal")
        await db.pause_account("acc", "RISK_CONTROL")
        await self._scan(FAIL)
        self.assertEqual(len(await self._events()), 1)
        await self._scan(FAIL)
        self.assertEqual(len(await self._events()), 2)

    async def test_offline_check_link_and_disabled_account_do_not_count(self) -> None:
        db = self.app.state.database
        await db.pause_account("acc", "RISK_CONTROL")
        for _ in range(3):
            await self._scan(OFFLINE)
        self.assertEqual(await self._events(), [])
        await self._scan(FAIL)
        self.assertEqual(await self._events(), [])

        # A confirmed-login re-sync resets the account, so the next pause starts counting from zero.
        await self.app.state.cookie_store.save(
            {"cookies": [{"name": n, "value": fixtures.SECRET, "domain": ".1688.com", "path": "/"}
                         for n in ("cookie1", "_m_h5_tk", "_m_h5_tk_enc")]},
            account_id="acc", display_name="acc", confirmed_login=True,
        )
        self.assertEqual((await db.get_account_state("acc"))["state"], "normal")
        await db.pause_account("acc", "RISK_CONTROL")
        await self._scan(FAIL)
        self.assertEqual(await self._events(), [])


if __name__ == "__main__":
    unittest.main()
