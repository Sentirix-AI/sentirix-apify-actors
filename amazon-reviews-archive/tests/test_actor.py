"""Unit tests for the Amazon Historical Reviews Archive Apify Actor."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sentirix import AsyncSentirixClient, ServerError

# Add actor root to sys.path so `src.main` imports cleanly.
ACTOR_ROOT = Path(__file__).resolve().parents[1]
if str(ACTOR_ROOT) not in sys.path:
    sys.path.insert(0, str(ACTOR_ROOT))

from src.main import (
    EVENT_REVIEW_ITEM,
    build_review_filters,
    extract_asin,
    parse_asins,
    run_reviews_archive,
)


def test_extract_and_parse_asins() -> None:
    assert extract_asin("b0c8m8jvmc") == "B0C8M8JVMC"
    assert extract_asin("https://www.amazon.com/dp/B0C8M8JVMC?th=1") == "B0C8M8JVMC"
    assert extract_asin("https://www.amazon.de/gp/product/B09XS7JWHH/ref=abc") == "B09XS7JWHH"
    assert extract_asin("https://www.amazon.co.uk/product-reviews/B07FZ8S74R") == "B07FZ8S74R"
    assert extract_asin("not-an-asin") is None

    parsed = parse_asins(
        [
            "B0C8M8JVMC",
            "https://www.amazon.com/dp/b0c8m8jvmc",
            "invalid",
            "B09XS7JWHH",
        ]
    )
    assert parsed == ["B0C8M8JVMC", "B09XS7JWHH"]


def test_build_review_filters_validation() -> None:
    filters = build_review_filters(
        "B0C8M8JVMC",
        {
            "minStar": 1,
            "maxStar": 3,
            "startDate": "2024-01-01",
            "endDate": "2025-12-31",
            "minWordCount": 25,
        },
    )
    assert [f.to_dict() for f in filters] == [
        {"column": "asin", "op": "eq", "values": ["B0C8M8JVMC"]},
        {"column": "review_star", "op": "gte", "values": [1]},
        {"column": "review_star", "op": "lte", "values": [3]},
        {"column": "review_date", "op": "gte", "values": ["2024-01-01"]},
        {"column": "review_date", "op": "lte", "values": ["2025-12-31"]},
        {"column": "review_word_count", "op": "gte", "values": [25]},
    ]

    with pytest.raises(ValueError, match="minStar cannot exceed maxStar"):
        build_review_filters("B0C8M8JVMC", {"minStar": 4, "maxStar": 2})

    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        build_review_filters("B0C8M8JVMC", {"startDate": "2024/01/01"})


@pytest.mark.asyncio
async def test_run_reviews_archive_charges_and_respects_budget_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pushed_batches: list[tuple[list[dict[str, Any]], str | None]] = []

    # Simulate a user budget cap allowing only 2 reviews out of 3 returned.
    async def fake_push_data(
        items: list[dict[str, Any]], *, charged_event_name: str | None = None
    ) -> Any:
        pushed_batches.append((list(items), charged_event_name))
        return SimpleNamespace(charged_count=2, event_charge_limit_reached=True)

    monkeypatch.setattr("src.main.Actor.push_data", fake_push_data)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["table"] == "product_review"
        assert body["market"] == "us"
        return httpx.Response(
            200,
            json={
                "request_id": "req-1",
                "table": "product_review",
                "market": "us",
                "credit_cost": 3,
                "data": [
                    {"asin": "B0C8M8JVMC", "review_id": "R1", "review_star": 5},
                    {"asin": "B0C8M8JVMC", "review_id": "R2", "review_star": 4},
                    {"asin": "B0C8M8JVMC", "review_id": "R3", "review_star": 3},
                ],
                "pagination": {
                    "limit": 100,
                    "offset": 0,
                    "returned": 3,
                    "has_more": False,
                    "next_offset": None,
                },
                "meta": {"schema_version": "1", "elapsed_ms": 15},
            },
        )

    async_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncSentirixClient(api_key="sk-test", http_client=async_http) as client:
        total = await run_reviews_archive(
            {"asins": ["https://www.amazon.com/dp/B0C8M8JVMC"], "market": "us"},
            client=client,
        )

    assert total == 2
    assert len(pushed_batches) == 1
    items, event_name = pushed_batches[0]
    assert event_name == EVENT_REVIEW_ITEM
    assert [row["review_id"] for row in items] == ["R1", "R2", "R3"]
    assert all(row["market"] == "us" for row in items)


@pytest.mark.asyncio
async def test_zero_charges_on_empty_or_upstream_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    push_calls: list[Any] = []

    async def fake_push_data(
        items: list[dict[str, Any]], *, charged_event_name: str | None = None
    ) -> Any:
        push_calls.append((items, charged_event_name))
        return SimpleNamespace(charged_count=len(items), event_charge_limit_reached=False)

    monkeypatch.setattr("src.main.Actor.push_data", fake_push_data)

    def error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            json={
                "request_id": "req-err",
                "error": {"code": "INTERNAL_ERROR", "message": "boom", "retryable": False},
            },
        )

    async_http = httpx.AsyncClient(transport=httpx.MockTransport(error_handler))
    async with AsyncSentirixClient(
        api_key="sk-test", max_retries=0, http_client=async_http
    ) as client:
        with pytest.raises(ServerError):
            await run_reviews_archive({"asins": ["B0C8M8JVMC"]}, client=client)

    assert push_calls == []
