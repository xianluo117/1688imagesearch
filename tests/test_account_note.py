"""Account note (备注) persistence and API contract."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import test_sku_api as fixtures

HEADERS = {"X-API-Key": fixtures.SEARCH_KEY}


class AccountNoteApiTests(unittest.IsolatedAsyncioTestCase):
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

    async def _listed(self, account_id: str) -> dict:
        body = (await self.client.get("/api/v1/accounts", headers=HEADERS)).json()
        return next(a for a in body["accounts"] if a["account_id"] == account_id)

    async def test_note_save_trim_clear_and_list(self) -> None:
        await self._add_account("acc_note")
        self.assertEqual((await self._listed("acc_note"))["note"], "")

        saved = await self.client.put(
            "/api/v1/accounts/acc_note/note", headers=HEADERS, json={"note": "  采购主号  "},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json(), {"account_id": "acc_note", "note": "采购主号"})
        self.assertEqual((await self._listed("acc_note"))["note"], "采购主号")

        cleared = await self.client.put("/api/v1/accounts/acc_note/note", headers=HEADERS, json={"note": ""})
        self.assertEqual(cleared.json()["note"], "")
        self.assertEqual((await self._listed("acc_note"))["note"], "")

    async def test_note_does_not_touch_state_version(self) -> None:
        await self._add_account("acc_v")
        before = await self.app.state.database.get_account_state("acc_v")
        await self.client.put("/api/v1/accounts/acc_v/note", headers=HEADERS, json={"note": "x"})
        after = await self.app.state.database.get_account_state("acc_v")
        self.assertEqual(before["updated_at"], after["updated_at"])

    async def test_note_validation_auth_and_missing_account(self) -> None:
        await self._add_account("acc_v2")
        too_long = await self.client.put(
            "/api/v1/accounts/acc_v2/note", headers=HEADERS, json={"note": "x" * 501},
        )
        self.assertEqual(too_long.status_code, 422)
        missing = await self.client.put("/api/v1/accounts/nope/note", headers=HEADERS, json={"note": "a"})
        self.assertEqual(missing.status_code, 404)
        for key in (None, "wrong", fixtures.UPLOAD_KEY):
            resp = await self.client.put(
                "/api/v1/accounts/acc_v2/note",
                headers={"X-API-Key": key} if key else {}, json={"note": "a"},
            )
            self.assertEqual(resp.status_code, 401)


if __name__ == "__main__":
    unittest.main()
