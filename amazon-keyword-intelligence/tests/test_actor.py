"""Unit tests for the Amazon Keyword, ABA Trends, SERP & Reverse-ASIN Apify Actor."""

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
    spec = importlib.util.spec_from_file_location("keyword_intelligence_main", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load_main()


@pytest.mark.asyncio
async def test_run_keyword_intelligence_all_modes(monkeypatch: pytest.MonkeyPatch) -> None:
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
                "request_id": "req-kw-1",
                "table": body["table"],
                "market": body["market"],
                "credit_cost": 1,
                "data": [{"keyword": "wireless earbuds"}],
                "pagination": {"limit": 20, "offset": 0, "returned": 1, "has_more": False, "next_offset": None},
                "meta": {"schema_version": "1", "elapsed_ms": 11},
            },
        )

    async_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncSentirixClient(api_key="sk-test", http_client=async_http) as client:
        await mod.run_keyword_intelligence(
            {"mode": "keyword_search", "keywordContains": "earbuds", "minSearchVolume90d": 1000, "maxItems": 5},
            client=client,
        )
        await mod.run_keyword_intelligence(
            {"mode": "aba_trend", "keywords": ["wireless earbuds"], "reportType": "month", "startDate": "2025-01-01"},
            client=client,
        )
        await mod.run_keyword_intelligence(
            {"mode": "serp", "market": "uk", "keywords": ["wireless earbuds"]},
            client=client,
        )
        await mod.run_keyword_intelligence(
            {"mode": "reverse_asin", "market": "de", "asins": ["B0C8M8JVMC"], "keywordsPerAsinLimit": 30},
            client=client,
        )
        await mod.run_keyword_intelligence(
            {"mode": "buyer_questions", "keywords": ["wireless earbuds"]},
            client=client,
        )

    assert seen_tables == [
        "keyword",
        "keyword_aba_trend",
        "keyword_serp_result",
        "product_keyword",
        "keyword_alexa_question",
    ]
    assert len(pushed) == 5
    assert all(ev == mod.EVENT_KEYWORD_ITEM for _, ev in pushed)


@pytest.mark.asyncio
async def test_keyword_search_rejects_non_us_market() -> None:
    async_http = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={})))
    async with AsyncSentirixClient(api_key="sk-test", http_client=async_http) as client:
        with pytest.raises(ValueError, match="market='us'"):
            await mod.run_keyword_intelligence({"mode": "keyword_search", "market": "uk"}, client=client)
