"""Unit tests for the Amazon Product Catalog, ASIN Details & Variants Apify Actor."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import httpx
import pytest
from sentirix import AsyncSentirixClient


def _load_main() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "src" / "main.py"
    spec = importlib.util.spec_from_file_location("product_catalog_main", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load_main()


def test_build_search_filters() -> None:
    filters = mod.build_search_filters(
        {
            "query": "earbuds",
            "brand": "Anker",
            "categoryId": "172282",
            "minPrice": 20,
            "maxPrice": 100,
            "minRating": 4.5,
            "minMonthlySales": 300,
            "shippingMethod": "fba",
        }
    )
    assert [f.to_dict() for f in filters] == [
        {"column": "title", "op": "like", "values": ["earbuds"]},
        {"column": "brand", "op": "like", "values": ["Anker"]},
        {"column": "category_path.id", "op": "eq", "values": ["172282"]},
        {"column": "price", "op": "gte", "values": [20.0]},
        {"column": "price", "op": "lte", "values": [100.0]},
        {"column": "rating", "op": "gte", "values": [4.5]},
        {"column": "month_sales", "op": "gte", "values": [300]},
        {"column": "shipping_method", "op": "eq", "values": ["FBA"]},
    ]


@pytest.mark.asyncio
async def test_run_product_catalog_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    pushed: list[tuple[list[dict[str, Any]], str | None]] = []
    seen_tables: list[str] = []

    async def fake_push(items: list[dict[str, Any]], *, charged_event_name: str | None = None) -> Any:
        pushed.append((list(items), charged_event_name))
        return SimpleNamespace(charged_count=len(items), event_charge_limit_reached=False)

    monkeypatch.setattr(mod.Actor, "push_data", fake_push)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_tables.append(body["table"])
        return httpx.Response(
            200,
            json={
                "request_id": "req-cat-1",
                "table": body["table"],
                "market": body["market"],
                "credit_cost": 1,
                "data": [{"asin": "B0C3CKXFC7", "title": "Sample"}],
                "pagination": {"limit": 20, "offset": 0, "returned": 1, "has_more": False, "next_offset": None},
                "meta": {"schema_version": "1", "elapsed_ms": 10},
            },
        )

    async_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncSentirixClient(api_key="sk-test", http_client=async_http) as client:
        t1 = await mod.run_product_catalog({"mode": "search", "query": "earbuds", "maxItems": 5}, client=client)
        t2 = await mod.run_product_catalog(
            {"mode": "detail", "market": "uk", "asins": ["B0C3CKXFC7"], "includeReviewInsight": True},
            client=client,
        )
        t3 = await mod.run_product_catalog(
            {"mode": "variants", "market": "uk", "asins": ["B0C3CKXFC7"]},
            client=client,
        )

    assert (t1, t2, t3) == (1, 1, 1)
    assert seen_tables == ["product_search", "product_detail", "product_variant"]
    assert all(ev == mod.EVENT_PRODUCT_ITEM for _, ev in pushed)
