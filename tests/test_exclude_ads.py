"""图搜去掉广告位（用户 2026-12-14）：先去广告再取前 limit 个；服务端工作器默认开启。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from image_search import SearchOptions  # noqa: E402
from image_search.image_search import ImageSearchClient, UploadContext  # noqa: E402
from image_search.parser import parse_page  # noqa: E402


def page():
    items = []
    for i in range(1, 7):
        ad = i % 2 == 1
        items.append({"data": {"offerId": str(i), "title": "t%d" % i,
                               "linkUrl": ("https://dj.1688.com/ci_bb?a=%d&e=x" % i) if ad
                               else "https://detail.1688.com/offer/%d.html" % i}})
    return parse_page({"data": {"OFFER": {"found": 6, "items": items}}})


class ExcludeAds(unittest.TestCase):
    def run_search(self, options):
        client = ImageSearchClient.__new__(ImageSearchClient)
        client.options = options
        with patch.object(ImageSearchClient, "search_page", return_value=page()):
            upload = UploadContext.__new__(UploadContext)
            object.__setattr__(upload, "image_id", "img") if hasattr(UploadContext, "__dataclass_fields__") else None
            return client.search_uploaded(upload)

    def test_ads_removed_before_limit(self):
        result = self.run_search(SearchOptions(result_limit=3, exclude_ads=True, request_interval=0))
        self.assertEqual([p.offer_id for p in result.products], ["2", "4", "6"])
        self.assertTrue(all("detail.1688.com" in p.link_url for p in result.products))

    def test_default_keeps_ads(self):
        result = self.run_search(SearchOptions(result_limit=3, request_interval=0))
        self.assertEqual([p.offer_id for p in result.products], ["1", "2", "3"])

    def test_worker_enables_exclude_ads(self):
        from api.worker import QueueTaskExecutor

        class S:
            search_ready_retries, search_ready_interval, max_image_bytes, search_http_timeout = 1, 0, 1024, 5
        ex = QueueTaskExecutor(None, None, S())
        with patch("api.worker.ImageSearchClient") as cls:
            ex._image_client([], None, "", 10)
        self.assertTrue(cls.call_args.kwargs["options"].exclude_ads)
        self.assertEqual(cls.call_args.kwargs["options"].result_limit, 10)


if __name__ == "__main__":
    unittest.main()
