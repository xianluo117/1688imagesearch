"""可订购库存 canBookCount：合成数据，无网络。"""
import unittest

from test_product_sku import URL, page, trade_page
from product_sku.parser import parse_detail
from api.sku_v2_converter import convert_result


class SkuStockTests(unittest.TestCase):
    def test_stock_exposed_in_v1_and_v2(self):
        value, model = trade_page()
        model["tradeModel"]["skuMap"][0]["canBookCount"] = 0
        model["tradeModel"]["skuMap"].append({"skuId": "902", "specAttrs": "蓝色" + chr(38) + "gt;M", "canBookCount": "1984"})
        result = parse_detail(page(value), URL)
        stocks = {sku.sku_id: sku.stock for sku in result.skus}
        self.assertEqual(stocks.get("901"), 0)
        if "902" in stocks:
            self.assertEqual(stocks["902"], 1984)
        self.assertEqual(result.to_dict()["skus"][0]["stock"], 0)
        v2 = convert_result(result).model_dump()
        self.assertEqual(v2["data"]["skus"][0]["stock"], 0)

    def test_missing_or_invalid_stock_is_unknown(self):
        for raw in (None, -1, 1.5, True, "abc"):
            value, model = trade_page()
            row = model["tradeModel"]["skuMap"][0]
            row.pop("canBookCount", None)
            if raw is not None:
                row["canBookCount"] = raw
            result = parse_detail(page(value), URL)
            self.assertTrue(result.ok)
            self.assertIsNone(result.skus[0].stock)


if __name__ == "__main__":
    unittest.main()
