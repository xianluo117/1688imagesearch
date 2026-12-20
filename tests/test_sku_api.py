"""Offline HTTP and thread-lifecycle tests; never contact 1688."""
import asyncio
from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from cryptography.fernet import Fernet

from api.app import create_app
from api.config import ConfigurationError, Settings
from api.cookie_store import CookieStoreError
from product_sku.models import ColorSizes, SizeDimension, Sku, SkuResult, Specification, SpecificationImage
from product_sku.client import ProductSkuClient

URL = "https://detail.1688.com/offer/898728774563.html"
SEARCH_KEY = "search-key-abcdefghijklmnopqrstuvwxyz"
UPLOAD_KEY = "upload-key-abcdefghijklmnopqrstuvwxyz"
SECRET = "synthetic-cookie-secret-do-not-expose"


def result(status="partial_success"):
    return SkuResult(
        "898728774563", URL, status, "sku_data_found",
        skus=[Sku("123456", [Specification(1, "sku1", "蓝色")])],
        warnings=["specification_names_unverified", "sku_completeness_unknown"],
    )


class ProductSkuApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.settings = Settings(
            cookie_upload_api_key=UPLOAD_KEY, search_api_key=SEARCH_KEY,
            cookie_encryption_key=Fernet.generate_key().decode("ascii"),
            database_path=Path(self.temp.name) / "sku-api.db", sku_max_concurrency=1,
        )
        self.app = create_app(self.settings)
        # Exercise real startup/stop without permitting graph-search workers to
        # make network requests, even if a regression accidentally creates tasks.
        self.patches = [
            patch("api.worker.download_image", AsyncMock(side_effect=AssertionError("unexpected download"))),
            patch("api.worker.ImageSearchClient", side_effect=AssertionError("unexpected image query")),
            patch("api.worker.ProductSkuClient"),
        ]
        for p in self.patches:
            value = p.start()
        self.factory = value
        self.fake = self.factory.return_value
        self.fake.__enter__.return_value = self.fake
        self.fake.fetch.return_value = result()
        self.lifespan = self.app.router.lifespan_context(self.app)
        await self.lifespan.__aenter__()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://testserver",
        )
        self.release = threading.Event()

    async def asyncTearDown(self):
        self.release.set()
        await self.client.aclose()
        await self.lifespan.__aexit__(None, None, None)
        for p in reversed(self.patches):
            p.stop()
        self.temp.cleanup()

    async def save_cookie(self):
        await self.app.state.cookie_store.save({"cookies": [
            {"name": name, "value": SECRET, "domain": ".1688.com", "path": "/"}
            for name in ("cookie1", "_m_h5_tk", "_m_h5_tk_enc")
        ]})

    async def post(self, body=None, key=SEARCH_KEY):
        return await self.client.post(
            "/api/v1/product-skus", json=body if body is not None else {"product_url": URL},
            headers={"X-API-Key": key} if key else {},
        )

    async def wait_for(self, predicate):
        async def poll():
            while not predicate():
                await asyncio.sleep(0.005)
        await asyncio.wait_for(poll(), 3)

    async def test_search_key_required_and_upload_key_rejected(self):
        for key in (None, "wrong", UPLOAD_KEY):
            response = await self.post(key=key)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["detail"]["code"], "INVALID_API_KEY")
        self.factory.assert_not_called()

    async def test_missing_cookie_queues_and_corrupt_cookie_is_safe_503(self):
        with patch.object(self.app.state.sku_service, "settings", replace(self.settings, sku_query_timeout_seconds=0.05)):
            response = await self.post()
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["detail"]["code"], "SKU_QUERY_TIMEOUT")
        task_id = response.json()["detail"]["task_id"]
        self.assertEqual((await self.app.state.database.get_queue_task(task_id)).status, "queued")
        await self.app.state.database.cancel_queue_task(task_id)
        await self.save_cookie()
        with patch.object(self.app.state.cookie_store, "load_version", AsyncMock(
            side_effect=CookieStoreError(SECRET),
        )):
            response = await self.post()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(SECRET, response.text)
        self.factory.assert_not_called()

    async def test_invalid_url_and_request_do_not_load_cookie(self):
        bodies = [
            {}, {"product_url": 123}, {"product_url": ""},
            {"product_url": URL, "cookie": "not-accepted"},
            *({"product_url": url} for url in (
                "http://127.0.0.1/offer/123.html", "https://example.com/offer/123.html",
                "https://user:password@detail.1688.com/offer/123.html",
                "https://detail.1688.com:443/offer/123.html",
                "https://detail.1688.com/offer/not-a-number.html",
            )),
        ]
        with patch.object(self.app.state.cookie_store, "load_active", AsyncMock()) as load:
            for body in bodies:
                response = await self.post(body)
                self.assertEqual(response.status_code, 422, response.text)
            load.assert_not_called()
        self.factory.assert_not_called()

    async def test_success_partial_result_canonical_url_and_no_image_tasks(self):
        await self.save_cookie()
        for status in ("success", "partial_success"):
            self.fake.fetch.return_value = result(status)
            response = await self.post({"product_url": URL.replace("https:", "http:") + "?a=1#x"})
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual(payload["status"], status)
            self.assertEqual(payload["sku_count"], 1)
            self.assertEqual(payload["warnings"], result().warnings)
            self.assertEqual(payload["skus"][0]["specifications"][0]["value"], "蓝色")
            self.assertIsNone(payload["skus"][0]["specifications"][0]["name"])
            self.assertEqual(payload["completeness"], "unknown")
            self.assertNotIn(SECRET, response.text)
        self.fake.fetch.assert_called_with(URL)
        self.assertEqual(self.fake.__exit__.call_count, 2)
        kwargs = self.factory.call_args.kwargs
        self.assertEqual(kwargs["timeout"], 20)
        self.assertEqual(kwargs["network_retries"], 0)
        self.assertEqual(kwargs["cookie_records"][0].value, SECRET)
        self.assertEqual(sum((await self.app.state.database.upload_task_counts()).values()), 0)
        self.assertEqual(sum((await self.app.state.database.product_task_counts()).values()), 0)

    async def test_real_client_parse_and_owned_session_close(self):
        await self.save_cookie()
        self.factory.side_effect = ProductSkuClient
        upstream = MagicMock()
        upstream.status_code = 200
        upstream.url = URL
        upstream.headers = {}
        upstream.iter_content.return_value = [
            b'<script type="application/json">{"offerId":"898728774563",'
            b'"pieceWeightScaleInfo":[{"skuId":"123456","sku1":"M"}]}</script>'
        ]
        with patch("product_sku.client.requests.Session") as session_factory:
            session = session_factory.return_value
            session.get.return_value = upstream
            response = await self.post()
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["status"], "partial_success")
            self.assertEqual(response.json()["skus"][0]["sku_id"], "123456")
            self.assertIn("specification_names_unverified", response.json()["warnings"])
            self.assertNotIn(SECRET, response.text)
            session.close.assert_called_once()
            upstream.close.assert_called_once()
            self.assertEqual(session.get.call_args.kwargs["timeout"], 20)

    async def test_sizes_prices_contract_and_legacy_defaults(self):
        await self.save_cookie()
        payload = result()
        color = Specification(1, "sku1", "蓝色", "颜色")
        payload.sizes = [SizeDimension(2, "sku2", "尺码", ["M", "L"])]
        payload.color_sizes = [ColorSizes(color, 2, "sku2", "尺码", ["M"])]
        payload.skus = [Sku("123456", [color, Specification(2, "sku2", "M", "尺码")],
                            price="39.80", currency="CNY", price_source="synthetic", price_basis="test_only")]
        self.fake.fetch.return_value = payload
        response = await self.post()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["sizes"][0]["values"], ["M", "L"])
        self.assertEqual(body["color_sizes"][0]["color"]["value"], "蓝色")
        self.assertEqual(body["color_sizes"][0]["values"], ["M"])
        self.assertEqual(body["skus"][0]["price"], "40")
        self.assertEqual(payload.skus[0].price, "39.80")
        self.assertEqual(body["skus"][0]["currency"], "CNY")
        self.fake.fetch.return_value = result()
        body = (await self.post()).json()
        self.assertEqual(body["sizes"], [])
        self.assertEqual(body["color_sizes"], [])
        for field in ("price", "currency", "price_source", "price_basis"):
            self.assertIsNone(body["skus"][0][field])
        properties = self.app.openapi()["components"]["schemas"]["ProductSkuResponse"]["properties"]
        self.assertIn("sizes", properties)
        self.assertIn("color_sizes", properties)

    async def test_spec_id_contract_and_null(self):
        await self.save_cookie()
        spec_id = "0123456789abcdef0123456789ABCDEF"
        for value in (spec_id, None):
            payload = result()
            payload.skus = [Sku("123456", [Specification(1, "sku1", "蓝色")], spec_id=value)]
            self.fake.fetch.return_value = payload
            response = await self.post()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["skus"][0]["sku_id"], "123456")
            self.assertEqual(response.json()["skus"][0]["spec_id"], value)
        schemas = self.app.openapi()["components"]["schemas"]
        self.assertTrue(any("spec_id" in model.get("properties", {}) for model in schemas.values()))

    async def test_specification_images_contract(self):
        await self.save_cookie()
        payload = result()
        payload.specification_images = [
            SpecificationImage(1, "sku1", "颜色", "蓝色", "https://img.example/blue.jpg"),
            SpecificationImage(2, "sku2", "尺码", "M", None),
        ]
        self.fake.fetch.return_value = payload
        response = await self.post()
        self.assertEqual(response.status_code, 200)
        images = response.json()["specification_images"]
        self.assertEqual(len(images), 2)
        self.assertEqual(images[0]["image_url"], "https://img.example/blue.jpg")
        self.assertIsNone(images[1]["image_url"])
        self.assertNotIn("image_url", response.json()["skus"][0])
        self.fake.fetch.return_value = result()
        self.assertEqual((await self.post()).json()["specification_images"], [])

    async def test_seller_ids_preserved_and_missing_are_null(self):
        await self.save_cookie()
        for user_id, member_id in (("987654321012345678", "synthetic_member-01"), (None, None)):
            payload = result()
            payload.seller_user_id = user_id
            payload.seller_member_id = member_id
            self.fake.fetch.return_value = payload
            response = await self.post()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["seller_user_id"], user_id)
            self.assertEqual(response.json()["seller_member_id"], member_id)
            self.assertNotIn("buyer_user_id", response.json())
            self.assertNotIn("seller_login_id", response.json())
        properties = self.app.openapi()["components"]["schemas"]["ProductSkuResponse"]["properties"]
        self.assertIn("seller_user_id", properties)
        self.assertIn("seller_member_id", properties)

    async def test_v1_title_present_and_null(self):
        await self.save_cookie()
        for title in ("中文商品标题", None):
            payload = result()
            payload.title = title
            self.fake.fetch.return_value = payload
            response = await self.post()
            self.assertEqual(response.status_code, 200)
            body = response.json()
            self.assertIn("title", body)
            self.assertEqual(body["title"], title)
            self.assertEqual(body["skus"][0]["sku_id"], "123456")
        properties = self.app.openapi()["components"]["schemas"]["ProductSkuResponse"]["properties"]
        self.assertIn("title", properties)
        self.assertNotIn("title", self.app.openapi()["components"]["schemas"]["ProductSkuResponse"].get("required", []))

    async def test_classified_failures_keep_result_and_warnings(self):
        await self.save_cookie()
        for status, code in (
            ("access_restricted", 502), ("login_required", 503),
            ("source_not_applicable", 200), ("parse_failed", 502), ("network_failed", 502),
        ):
            self.fake.fetch.return_value = SkuResult(
                "898728774563", URL, status, "fixed_reason", warnings=["fixed_warning"],
            )
            response = await self.post()
            self.assertEqual(response.status_code, code, response.text)
            self.assertEqual(response.json()["status"], status)
            self.assertEqual(response.json()["reason"], "fixed_reason")
            self.assertEqual(response.json()["warnings"], ["fixed_warning"])
            self.assertEqual(response.json()["sizes"], [])
            self.assertEqual(response.json()["color_sizes"], [])
            version = await self.app.state.database.get_active_cookie()
            await self.app.state.database.store_cookie(
                version[1], cookie_count=version[2], exported_at=None, confirmed_login=True,
            )

    async def test_unusable_cookie_constructor_and_exception_redaction(self):
        await self.save_cookie()
        self.factory.side_effect = ValueError(SECRET)
        response = await self.post()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(SECRET, response.text)
        self.factory.side_effect = None
        self.fake.fetch.side_effect = RuntimeError(SECRET)
        response = await self.post()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(SECRET, response.text)
        self.fake.__exit__.assert_called_once()
        self.fake.fetch.side_effect = None
        self.assertEqual((await self.post()).status_code, 200)

    def block_fetch(self):
        started = threading.Event()
        def fetch(_url):
            started.set()
            if not self.release.wait(5):
                raise RuntimeError("test release timeout")
            return result()
        self.fake.fetch.side_effect = fetch
        return started

    async def test_busy_cancel_keeps_slot_until_thread_and_session_finish(self):
        await self.save_cookie()
        self.app.state.database.queue_capacity = 1
        started = self.block_fetch()
        first = asyncio.create_task(self.post())
        await self.wait_for(started.is_set)
        busy = await self.post()
        self.assertEqual(busy.status_code, 429)
        self.assertEqual(busy.json()["detail"]["code"], "QUEUE_FULL")
        # The event loop remains usable while the network worker is blocked.
        self.assertEqual((await self.client.get("/health")).status_code, 200)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        self.assertEqual((await self.post()).status_code, 429)
        self.fake.__exit__.assert_not_called()
        self.assertEqual(self.factory.call_count, 1)
        self.release.set()
        await self.wait_for(lambda: not self.app.state.scheduler._jobs)
        self.fake.__exit__.assert_called_once()
        self.assertEqual((await self.post()).status_code, 200)

    async def test_timeout_keeps_slot_and_shutdown_drains_thread(self):
        await self.save_cookie()
        self.app.state.database.queue_capacity = 1
        self.app.state.sku_service.settings = replace(self.settings, sku_query_timeout_seconds=0.05)
        started = self.block_fetch()
        first = asyncio.create_task(self.post())
        await self.wait_for(started.is_set)
        response = await first
        self.assertEqual(response.status_code, 504)
        self.assertEqual((await self.post()).status_code, 429)
        stop = asyncio.create_task(self.app.state.scheduler.stop())
        await asyncio.sleep(0.02)
        self.assertFalse(stop.done())
        self.assertEqual((await self.post()).status_code, 503)
        self.release.set()
        await asyncio.wait_for(stop, 3)
        self.fake.__exit__.assert_called_once()

    async def test_paused_queue_wait_timeout_preserves_task(self):
        await self.save_cookie()
        service = self.app.state.sku_service
        service.settings = replace(self.settings, sku_query_timeout_seconds=0.05)
        await self.app.state.database.pause_scheduler("manual_test")
        response = await self.post()
        self.assertEqual(response.status_code, 504)
        task_id = response.json()["detail"]["task_id"]
        self.assertEqual(response.headers["location"], response.json()["detail"]["query_url"])
        task = await self.app.state.database.get_queue_task(task_id)
        self.assertEqual(task.status, "queued")
        self.assertFalse(task.cancel_requested)
        self.fake.fetch.assert_not_called()
        await self.app.state.scheduler.resume()
        task = await self.app.state.scheduler.wait_for_task(task_id, timeout=3)
        self.assertEqual(task.status, "succeeded")
        self.fake.fetch.assert_called_once_with(URL)
        self.fake.__exit__.assert_called_once()

    async def test_openapi_has_typed_route(self):
        schema = self.app.openapi()
        operation = schema["paths"]["/api/v1/product-skus"]["post"]
        self.assertEqual(operation["responses"]["200"]["content"]["application/json"]["schema"],
                         {"$ref": "#/components/schemas/ProductSkuResponse"})

    def test_sku_settings_limits(self):
        for changes in (
            {"sku_max_concurrency": 0}, {"sku_max_concurrency": 9},
            {"sku_http_timeout": 121}, {"sku_http_timeout": float("nan")},
            {"sku_query_timeout_seconds": float("inf")}, {"sku_query_timeout_seconds": 0},
        ):
            with self.assertRaises(ConfigurationError):
                replace(self.settings, **changes)


if __name__ == "__main__":
    unittest.main()
