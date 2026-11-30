"""One-request title diagnosis; no page persistence or cookie output."""
import asyncio
import json
import re
from unittest.mock import patch

import diagnose_product_sku as diagnosis
from product_sku.client import ProductSkuClient
from product_sku.extraction import Page, json_roots
from product_sku.parser import _path, _seller_candidate, _verified_model, parse_detail
from product_sku.urls import normalize_url

found = False
request_count = 0


def emit_title(source, title):
    global found
    found = True
    print(json.dumps({"source": source, "title": title}, ensure_ascii=False))


def scan(node, path, depth=0):
    if not isinstance(node, dict) or depth > 12:
        return
    for key, value in node.items():
        if key.lower() in {"title", "subject", "offertitle", "producttitle", "offername"}:
            if isinstance(value, str) and value.strip():
                emit_title(path + "." + key, value)
        elif isinstance(value, dict) and not re.search(
            r"recommend|related|similar|guess|suggest|hotoffer", key, re.I
        ):
            scan(value, path + "." + key, depth + 1)


def inspect_page(text, url):
    page = Page(text)
    if not page.blocked:
        urls = page.meta.get("og:url", set())
        bound = False
        if len(urls) == 1:
            try:
                bound = normalize_url(next(iter(urls)))[0] == diagnosis.PRODUCT_ID
            except ValueError:
                pass
        if bound:
            for title in sorted(page.meta.get("og:title", set())):
                emit_title("meta og:title; og:url matches current product", title)
        roots, _ = json_roots(page)
        for root in roots:
            model = _verified_model(root, diagnosis.PRODUCT_ID) if isinstance(root, dict) else None
            if model is None:
                continue
            scan(_path(model, "offerDetail"),
                 "result.global.globalData.model.offerDetail [product verified]")
            scan(_seller_candidate(root, diagnosis.PRODUCT_ID),
                 "result.data.Root.fields.dataJson.offerBaseInfo [product verified]")
            scan(_path(root, "result", "data", "title", "fields"),
                 "result.data.title.fields [root verified]")
        if not found:
            print(json.dumps({"result": "no_title_in_checked_sources", "meta_product_bound": bound}))
    return parse_detail(text, url)


original_fetch = ProductSkuClient.fetch


def single_fetch(client, url):
    original_get = client.session.get

    def single_get(*args, **kwargs):
        global request_count
        if request_count >= 1:
            raise RuntimeError("one_request_limit")
        request_count += 1
        return original_get(*args, **kwargs)

    with patch.object(client.session, "get", single_get):
        result = original_fetch(client, url)
    if not found and not result.ok:
        print(json.dumps({"failure": result.status, "reason": result.reason}))
    return result


if __name__ == "__main__":
    try:
        with patch.object(diagnosis, "inspect_page", inspect_page), \
                patch.object(diagnosis, "emit", lambda *args, **kwargs: None), \
                patch.object(ProductSkuClient, "fetch", single_fetch):
            asyncio.run(diagnosis.run())
        if request_count == 0:
            print(json.dumps({"failure": "no_request_started_check_local_configuration"}))
    except Exception as exc:
        print(json.dumps({"failure": type(exc).__name__}))
        raise SystemExit(1) from None
