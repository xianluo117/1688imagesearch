"""API and persistence tests for key management and dynamic SKU client policies."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

HAS_DEPS = all(
    importlib.util.find_spec(mod) is not None for mod in ("fastapi", "httpx", "cryptography")
)


@unittest.skipUnless(HAS_DEPS, "fastapi/httpx/cryptography not installed in current python environment")
class KeysManagementApiTests(unittest.IsolatedAsyncioTestCase):
    SEARCH_KEY = "search-key-0123456789abcdef-master"
    UPLOAD_KEY = "upload-key-0123456789abcdef-master"

    def _make_app(self, db_path: Path, enc_key: str, *, sku_client_keys=()):
        from api.app import create_app
        from api.config import Settings

        settings = Settings(
            cookie_upload_api_key=self.UPLOAD_KEY,
            search_api_key=self.SEARCH_KEY,
            cookie_encryption_key=enc_key,
            database_path=db_path,
            sku_client_keys=sku_client_keys,
            env_sku_client_keys=sku_client_keys,
        )
        return create_app(settings)

    async def test_keys_lifecycle_persistence_and_sku_auth(self) -> None:
        import httpx
        from cryptography.fernet import Fernet
        from api.sku_keys import SkuClientKey, SkuPolicy

        enc_key = Fernet.generate_key().decode("ascii")
        env_client = SkuClientKey(
            "env-erp", "env-erp-secret-0123456789abcdef", SkuPolicy(priority=1, weight=2)
        )
        headers = {"X-API-Key": self.SEARCH_KEY}

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "keys.db"
            app = self._make_app(db_path, enc_key, sku_client_keys=(env_client,))

            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://testserver"
                ) as client:
                    # 1. Auth required
                    unauth = await client.get("/api/v1/keys")
                    self.assertEqual(unauth.status_code, 401)

                    # 2. Initial state masks secrets
                    res = await client.get("/api/v1/keys", headers=headers)
                    self.assertEqual(res.status_code, 200)
                    self.assertEqual(res.headers["cache-control"], "no-store")
                    body = res.json()
                    self.assertFalse(body["persisted_in_db"])
                    raw_text = res.text
                    self.assertNotIn(self.SEARCH_KEY, raw_text)
                    self.assertNotIn(self.UPLOAD_KEY, raw_text)
                    self.assertNotIn(env_client.secret, raw_text)
                    self.assertEqual(len(body["sku_keys"]), 1)
                    self.assertEqual(body["sku_keys"][0]["name"], "env-erp")

                    # 3. Verify upload key endpoint
                    ok_verify = await client.post(
                        "/api/v1/keys/verify-upload-key",
                        headers=headers,
                        json={"api_key": self.UPLOAD_KEY},
                    )
                    self.assertEqual(ok_verify.json(), {"matched": True})
                    bad_verify = await client.post(
                        "/api/v1/keys/verify-upload-key",
                        headers=headers,
                        json={"api_key": self.SEARCH_KEY},
                    )
                    self.assertEqual(bad_verify.json(), {"matched": False})

                    invalid = await client.post(
                        "/api/v1/keys/verify-upload-key", headers=headers,
                        json={"api_key": {"secret": self.UPLOAD_KEY}},
                    )
                    self.assertEqual(invalid.status_code, 422)
                    self.assertNotIn(self.UPLOAD_KEY, invalid.text)
                    unicode_verify = await client.post(
                        "/api/v1/keys/verify-upload-key", headers=headers, json={"api_key": "中文"},
                    )
                    self.assertEqual(unicode_verify.json(), {"matched": False})

                    # 4. Update default policy
                    def_res = await client.put(
                        "/api/v1/keys/default-policy",
                        headers=headers,
                        json={"priority": 2, "weight": 4},
                    )
                    self.assertEqual(def_res.status_code, 200)
                    self.assertEqual(def_res.json()["default_sku_policy"], {"priority": 2, "weight": 4})
                    self.assertEqual(app.state.database._sku_policies["default"], SkuPolicy(2, 4))

                    # 5. Create SKU key (auto-generated secret)
                    create_res = await client.post(
                        "/api/v1/keys/sku",
                        headers=headers,
                        json={"name": "vip-client", "priority": 10, "weight": 3},
                    )
                    self.assertEqual(create_res.status_code, 200)
                    created = create_res.json()
                    vip_secret = created["secret"]
                    self.assertEqual(create_res.headers["cache-control"], "no-store")
                    self.assertGreaterEqual(len(vip_secret), 24)
                    self.assertEqual(created["client"]["name"], "vip-client")
                    vip_identity = app.state.settings.sku_client_keys[-1].queue_identity
                    self.assertNotEqual(vip_identity, "vip-client")
                    self.assertEqual(app.state.database._sku_policies[vip_identity], SkuPolicy(10, 3))

                    # Duplicate name / colliding secret rejected
                    dup_res = await client.post(
                        "/api/v1/keys/sku",
                        headers=headers,
                        json={"name": "vip-client"},
                    )
                    self.assertEqual(dup_res.status_code, 409)

                    collide_res = await client.post(
                        "/api/v1/keys/sku",
                        headers=headers,
                        json={"name": "bad-dup-secret", "secret": self.SEARCH_KEY},
                    )
                    self.assertEqual(collide_res.status_code, 409)

                    short_res = await client.post(
                        "/api/v1/keys/sku",
                        headers=headers,
                        json={"name": "short-key", "secret": "too-short"},
                    )
                    self.assertEqual(short_res.status_code, 422)

                    # 6. SKU route authenticates new key (passes auth -> 422 on bad URL or 404 on missing task)
                    sku_ok = await client.get(
                        "/api/v2/sku-tasks/nonexistent",
                        headers={"X-API-Key": vip_secret},
                    )
                    self.assertEqual(sku_ok.status_code, 404)

                    # Disable key -> immediately 401 and removed from active _sku_policies
                    dis_res = await client.put(
                        "/api/v1/keys/sku/vip-client",
                        headers=headers,
                        json={"enabled": False},
                    )
                    self.assertEqual(dis_res.status_code, 200)
                    self.assertNotIn(vip_identity, app.state.database._sku_policies)
                    sku_disabled = await client.get(
                        "/api/v2/sku-tasks/nonexistent",
                        headers={"X-API-Key": vip_secret},
                    )
                    self.assertEqual(sku_disabled.status_code, 401)

                    # Re-enable and rotate
                    rot_res = await client.put(
                        "/api/v1/keys/sku/vip-client",
                        headers=headers,
                        json={"enabled": True, "rotate": True, "priority": 20, "weight": 5},
                    )
                    self.assertEqual(rot_res.status_code, 200)
                    rotated_secret = rot_res.json()["secret"]
                    self.assertNotEqual(rotated_secret, vip_secret)
                    self.assertEqual(app.state.database._sku_policies[vip_identity], SkuPolicy(20, 5))

                    old_fail = await client.get(
                        "/api/v2/sku-tasks/nonexistent",
                        headers={"X-API-Key": vip_secret},
                    )
                    self.assertEqual(old_fail.status_code, 401)
                    new_ok = await client.get(
                        "/api/v2/sku-tasks/nonexistent",
                        headers={"X-API-Key": rotated_secret},
                    )
                    self.assertEqual(new_ok.status_code, 404)

            # 7. Restart persistence: new app instance loads encrypted runtime_sku_keys from SQLite
            app2 = self._make_app(db_path, enc_key, sku_client_keys=(env_client,))
            async with app2.router.lifespan_context(app2):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app2), base_url="http://testserver"
                ) as client2:
                    restored = await client2.get("/api/v1/keys", headers=headers)
                    self.assertEqual(restored.status_code, 200)
                    rbody = restored.json()
                    self.assertTrue(rbody["persisted_in_db"])
                    self.assertEqual(rbody["default_sku_policy"], {"priority": 2, "weight": 4})
                    names = [item["name"] for item in rbody["sku_keys"]]
                    self.assertEqual(names, ["env-erp", "vip-client"])
                    self.assertEqual(app2.state.database._sku_policies[vip_identity], SkuPolicy(20, 5))

                    # Delete & reset to env
                    del_res = await client2.delete("/api/v1/keys/sku/vip-client", headers=headers)
                    self.assertEqual(del_res.status_code, 200)
                    self.assertEqual([k["name"] for k in del_res.json()["sku_keys"]], ["env-erp"])

                    recreated = await client2.post(
                        "/api/v1/keys/sku", headers=headers, json={"name": "vip-client"}
                    )
                    self.assertEqual(recreated.status_code, 200)
                    self.assertNotEqual(app2.state.settings.sku_client_keys[-1].queue_identity, vip_identity)

                    reset_res = await client2.post("/api/v1/keys/sku/reset-env", headers=headers)
                    self.assertEqual(reset_res.status_code, 200)
                    self.assertFalse(reset_res.json()["persisted_in_db"])
                    self.assertEqual(reset_res.json()["default_sku_policy"], {"priority": 0, "weight": 1})


if __name__ == "__main__":
    unittest.main()
