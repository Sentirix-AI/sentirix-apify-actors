"""Unit tests for the Amazon Price & BSR History Data Apify Actor."""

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
    spec = importlib.util.spec_from_file_location("price_bsr_history_main", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load_main()


def test_build_history_filters_and_validation() -> None:
    filters = mod.build_history_filters(
        ["B0C8M8JVMC", "B09XS7JWHH"],
        {"startDate": "2026-01-01", "endDate": "2026-03-31"},
    )
    assert [f.to_dict() for f in filters] == [
        {"column": "asin", "op": "in", "values": ["B0C8M8JVMC", "B09XS7JWHH"]},
        {"column": "history_data.date", "op": "gte", "values": ["2026-01-01"]},
        {"column": "history_data.date", "op": "lte", "values": ["2026-03-31"]},
    ]
    with pytest.raises(ValueError, match="startDate cannot be after endDate"):
        mod.build_history_filters(["B0C8M8JVMC"], {"startDate": "2026-05-01", "endDate": "2026-01-01"})


@pytest.mark.asyncio
async def test_run_price_bsr_history_enriches_and_charges(monkeypatch: pytest.MonkeyPatch) -> None:
    pushed: list[tuple[list[dict[str, Any]], str | None]] = []

    async def fake_push(items: list[dict[str, Any]], *, charged_event_name: str | None = None) -> Any:
        pushed.append((list(items), charged_event_name))
        return SimpleNamespace(charged_count=len(items), event_charge_limit_reached=False)

    monkeypatch.setattr(mod.Actor, "push_data", fake_push)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["table"] == "product_history"
        assert body["market"] == "de"
        return httpx.Response(
            200,
            json={
                "request_id": "req-hist-1",
                "table": "product_history",
                "market": "de",
                "credit_cost": 1,
                "data": [
                    {
                        "asin": "B0C8M8JVMC",
                        "granularity": "day",
                        "history_data": [
                            {"date": "2026-01-01", "price": 32.0, "main_bestseller_rank": 500},
                            {"date": "2026-01-02", "price": 29.99, "main_bestseller_rank": 420},
                        ],
                    }
                ],
                "pagination": {"limit": 1, "offset": 0, "returned": 1, "has_more": False, "next_offset": None},
                "meta": {"schema_version": "1", "elapsed_ms": 20},
            },
        )

    async_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncSentirixClient(api_key="sk-test", http_client=async_http) as client:
        total = await mod.run_price_bsr_history(
            {"asins": ["https://www.amazon.de/dp/B0C8M8JVMC"], "market": "de"},
            client=client,
        )

    assert total == 1
    assert len(pushed) == 1
    items, event_name = pushed[0]
    assert event_name == mod.EVENT_HISTORY_RECORD
    assert items[0]["points_count"] == 2
    assert items[0]["latest_date"] == "2026-01-02"
    assert items[0]["latest_price"] == 29.99
    assert items[0]["latest_bsr"] == 420
