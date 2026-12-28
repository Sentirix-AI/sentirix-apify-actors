"""Unit tests for the Amazon Niche & Category Insights Data Apify Actor."""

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
    spec = importlib.util.spec_from_file_location("niche_insights_main", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load_main()


def test_build_niche_filters_requires_lookup_key() -> None:
    with pytest.raises(ValueError, match="requires at least one"):
        mod.build_niche_filters({})

    filters = mod.build_niche_filters(
        {
            "nicheName": "mini pc",
            "asins": ["https://www.amazon.com/dp/B0F6VY6QNB"],
            "searchTerms": ["mini computer"],
        }
    )
    assert [f.to_dict() for f in filters] == [
        {"column": "niche_name", "op": "like", "values": ["mini pc"]},
        {"column": "top_product.asin", "op": "eq", "values": ["B0F6VY6QNB"]},
        {"column": "search_terms.search_term", "op": "eq", "values": ["mini computer"]},
    ]


@pytest.mark.asyncio
async def test_run_niche_insights_all_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    pushed: list[tuple[list[dict[str, Any]], str | None]] = []
    seen_payloads: list[dict[str, Any]] = []

    async def fake_push(items: list[dict[str, Any]], *, charged_event_name: str | None = None) -> Any:
        pushed.append((list(items), charged_event_name))
        return SimpleNamespace(charged_count=len(items), event_charge_limit_reached=False)

    monkeypatch.setattr(mod.Actor, "push_data", fake_push)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append(body)
        return httpx.Response(
            200,
            json={
                "request_id": "req-ni-1",
                "table": body["table"],
                "market": body["market"],
                "credit_cost": 1,
                "data": [{"category_id": "3024148011"}],
                "pagination": {"limit": 20, "offset": 0, "returned": 1, "has_more": False, "next_offset": None},
                "meta": {"schema_version": "1", "elapsed_ms": 14},
            },
        )

    async_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncSentirixClient(api_key="sk-test", http_client=async_http) as client:
        await mod.run_niche_insights(
            {"mode": "niche", "nicheName": "wireless earbuds", "maxItems": 5},
            client=client,
        )
        await mod.run_niche_insights(
            {"mode": "category_insight", "categoryIds": ["3024148011"]},
            client=client,
        )
        await mod.run_niche_insights(
            {
                "mode": "category_tree",
                "market": "uk",
                "categoryIds": ["172282"],
                "includeBestsellers": True,
                "rankingProductLimit": 15,
            },
            client=client,
        )

    assert [p["table"] for p in seen_payloads] == ["niche", "category_insight", "category"]
    assert "bestseller" in seen_payloads[2]["columns"]
    assert {"column": "bestseller.product_limit", "op": "eq", "values": [15]} in seen_payloads[2]["filters"]
    assert len(pushed) == 3
    assert all(ev == mod.EVENT_INSIGHT_ITEM for _, ev in pushed)
