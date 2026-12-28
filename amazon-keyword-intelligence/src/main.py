"""Apify Actor: Amazon Keyword, ABA Trends, SERP & Reverse-ASIN Data powered by Sentirix.ai."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

from apify import Actor
from sentirix import AsyncSentirixClient, Filter, SentirixError, eq, gte, in_, like, lte

EVENT_KEYWORD_ITEM = "keyword-item"
SUPPORTED_MODES = frozenset(
    {"keyword_search", "aba_trend", "serp", "reverse_asin", "buyer_questions"}
)
SUPPORTED_MARKETS = frozenset({"us", "uk", "de"})
SUPPORTED_KEYWORD_SORTS = frozenset(
    {
        "search_volumn_t90",
        "search_volumn_t360",
        "search_volumn_growth_t90",
        "search_volumn_growth_t360",
        "click_count_t360",
        "cvr_t360",
        "ctr_t360",
        "order_count_t360",
        "month_aba.rank",
        "week_aba.rank",
    }
)
PUSH_BATCH_SIZE = 50
LOOKUP_CHUNK_SIZE = 20

KEYWORD_COLUMNS = (
    "keyword",
    "search_volumn_t90",
    "search_volumn_t360",
    "search_volumn_growth_t90",
    "search_volumn_growth_t360",
    "click_count_t360",
    "cvr_t360",
    "ctr_t360",
    "order_count_t360",
    "month_aba",
    "week_aba",
)
ABA_TREND_COLUMNS = ("keyword", "report_type", "trends")
SERP_COLUMNS = ("keyword", "serp_results")
REVERSE_ASIN_COLUMNS = ("asin", "keywords_limit", "keywords")
BUYER_QUESTION_COLUMNS = ("keyword", "question_list", "answers")

_ASIN_EXACT_RE = re.compile(r"^[A-Z0-9]{10}$")
_ASIN_URL_RE = re.compile(
    r"(?:/dp/|/gp/product/|/product-reviews/|/ASIN/|asin=)([A-Z0-9]{10})(?:[/?&#]|$)",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_strings(raw_items: Any) -> list[str]:
    if not isinstance(raw_items, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        if not isinstance(item, str):
            continue
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def parse_asins(raw_items: Sequence[Any]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        if not isinstance(item, str):
            continue
        cleaned = item.strip()
        if not cleaned:
            continue
        upper = cleaned.upper()
        asin: str | None = None
        if _ASIN_EXACT_RE.match(upper):
            asin = upper
        else:
            match = _ASIN_URL_RE.search(cleaned)
            if match:
                asin = match.group(1).upper()
        if asin and asin not in seen:
            seen.add(asin)
            out.append(asin)
    return out


def build_keyword_search_filters(actor_input: Mapping[str, Any]) -> list[Filter]:
    filters: list[Filter] = []
    keywords = parse_strings(actor_input.get("keywords"))
    if keywords:
        filters.append(eq("keyword", keywords[0]) if len(keywords) == 1 else in_("keyword", keywords))
    if actor_input.get("keywordContains"):
        filters.append(like("keyword", str(actor_input["keywordContains"]).strip()))
    if actor_input.get("minSearchVolume90d") is not None:
        filters.append(gte("search_volumn_t90", int(actor_input["minSearchVolume90d"])))
    if actor_input.get("maxMonthlyAbaRank") is not None:
        filters.append(lte("month_aba.rank", int(actor_input["maxMonthlyAbaRank"])))
    return filters


async def flush_batch(batch: list[dict[str, Any]]) -> tuple[int, bool]:
    if not batch:
        return 0, False
    charge_result = await Actor.push_data(batch, charged_event_name=EVENT_KEYWORD_ITEM)
    charged = getattr(charge_result, "charged_count", len(batch))
    limit_reached = bool(getattr(charge_result, "event_charge_limit_reached", False))
    pushed = charged if isinstance(charged, int) else len(batch)
    batch.clear()
    return pushed, limit_reached


async def run_keyword_intelligence(
    actor_input: Mapping[str, Any],
    *,
    client: AsyncSentirixClient,
) -> int:
    """Execute one of the 5 Amazon keyword intelligence modes."""
    mode = str(actor_input.get("mode") or "keyword_search").strip().lower()
    if mode not in SUPPORTED_MODES:
        raise ValueError(
            f"Unsupported mode {mode!r}; expected one of: "
            "keyword_search, aba_trend, serp, reverse_asin, buyer_questions"
        )

    market = str(actor_input.get("market") or "us").strip().lower()
    if market not in SUPPORTED_MARKETS:
        raise ValueError(f"Unsupported market {market!r}; expected one of: us, uk, de")
    if mode == "keyword_search" and market != "us":
        raise ValueError("keyword_search mode currently supports market='us' only")

    sort_order = str(actor_input.get("sortOrder") or "desc").strip().lower()
    if sort_order not in ("asc", "desc"):
        raise ValueError(f"Unsupported sortOrder: {sort_order!r}")

    if mode == "keyword_search":
        filters = build_keyword_search_filters(actor_input)
        sort_by = str(actor_input.get("sortBy") or "search_volumn_t90").strip()
        if sort_by not in SUPPORTED_KEYWORD_SORTS:
            raise ValueError(f"Unsupported sortBy: {sort_by!r}")
        max_items = int(actor_input.get("maxItems") or 50)
        if not 1 <= max_items <= 5000:
            raise ValueError("maxItems must be between 1 and 5000")

        total_pushed = 0
        batch: list[dict[str, Any]] = []
        async for row in client.iter_query(
            table="keyword",
            market=market,
            columns=KEYWORD_COLUMNS,
            filters=filters,
            sort={sort_by: sort_order},  # type: ignore[dict-item]
            page_size=min(100, max_items),
            max_rows=max_items,
        ):
            batch.append({"mode": mode, "market": market, **row})
            if len(batch) >= PUSH_BATCH_SIZE:
                pushed, limit_reached = await flush_batch(batch)
                total_pushed += pushed
                if limit_reached:
                    return total_pushed
        if batch:
            pushed, _ = await flush_batch(batch)
            total_pushed += pushed
        return total_pushed

    if mode == "reverse_asin":
        raw_asins = actor_input.get("asins")
        if not isinstance(raw_asins, list) or not raw_asins:
            raise ValueError("reverse_asin mode requires a non-empty 'asins' array")
        asins = parse_asins(raw_asins)
        if not asins:
            raise ValueError("No valid 10-character Amazon ASINs found in 'asins'")

        kw_limit = actor_input.get("keywordsPerAsinLimit")
        kw_limit_int = int(kw_limit) if kw_limit is not None else None
        if kw_limit_int is not None and not 1 <= kw_limit_int <= 500:
            raise ValueError("keywordsPerAsinLimit must be between 1 and 500")

        total_pushed = 0
        for start in range(0, len(asins), LOOKUP_CHUNK_SIZE):
            chunk = asins[start : start + LOOKUP_CHUNK_SIZE]
            filters: list[Filter] = [
                eq("asin", chunk[0]) if len(chunk) == 1 else in_("asin", chunk)
            ]
            if kw_limit_int is not None:
                filters.append(eq("keywords_limit", kw_limit_int))
            resp = await client.query(
                table="product_keyword",
                market=market,
                columns=REVERSE_ASIN_COLUMNS,
                filters=filters,
                limit=len(chunk),
            )
            if not resp.data:
                continue
            batch = [{"mode": mode, "market": market, **row} for row in resp.data]
            pushed, limit_reached = await flush_batch(batch)
            total_pushed += pushed
            if limit_reached:
                return total_pushed
        return total_pushed

    # Keyword-keyed lookup modes: aba_trend, serp, buyer_questions
    keywords = parse_strings(actor_input.get("keywords"))
    if not keywords:
        raise ValueError(f"Mode {mode!r} requires a non-empty 'keywords' array")

    extra_filters: list[Filter] = []
    sort_spec: dict[str, Any] | None = None
    if mode == "aba_trend":
        report_type = str(actor_input.get("reportType") or "month").strip().lower()
        if report_type not in ("month", "week"):
            raise ValueError("reportType must be 'month' or 'week'")
        extra_filters.append(eq("report_type", report_type))
        start_date = actor_input.get("startDate")
        end_date = actor_input.get("endDate")
        if start_date:
            s = str(start_date).strip()
            if not _DATE_RE.match(s):
                raise ValueError("startDate must match YYYY-MM-DD")
            extra_filters.append(gte("trends.report_date", s))
        if end_date:
            e = str(end_date).strip()
            if not _DATE_RE.match(e):
                raise ValueError("endDate must match YYYY-MM-DD")
            extra_filters.append(lte("trends.report_date", e))
        if start_date and end_date and str(start_date).strip() > str(end_date).strip():
            raise ValueError("startDate cannot be after endDate")
        sort_spec = {"trends.report_date": sort_order}
        table, columns = "keyword_aba_trend", ABA_TREND_COLUMNS
    elif mode == "serp":
        table, columns = "keyword_serp_result", SERP_COLUMNS
    else:
        table, columns = "keyword_alexa_question", BUYER_QUESTION_COLUMNS

    total_pushed = 0
    for start in range(0, len(keywords), LOOKUP_CHUNK_SIZE):
        chunk = keywords[start : start + LOOKUP_CHUNK_SIZE]
        kw_filter = eq("keyword", chunk[0]) if len(chunk) == 1 else in_("keyword", chunk)
        resp = await client.query(
            table=table,
            market=market,
            columns=columns,
            filters=[kw_filter, *extra_filters],
            sort=sort_spec,
            limit=len(chunk),
        )
        if not resp.data:
            continue
        batch = [{"mode": mode, "market": market, **row} for row in resp.data]
        pushed, limit_reached = await flush_batch(batch)
        total_pushed += pushed
        if limit_reached:
            return total_pushed

    return total_pushed


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        api_key = (os.getenv("SENTIRIX_API_KEY") or "").strip()
        if not api_key:
            await Actor.fail(
                status_message="Missing SENTIRIX_API_KEY secret environment variable on Actor."
            )
            return

        base_url = (os.getenv("SENTIRIX_BASE_URL") or "https://api.sentirix.ai").strip()

        async with AsyncSentirixClient(api_key=api_key, base_url=base_url) as client:
            try:
                total = await run_keyword_intelligence(actor_input, client=client)
            except ValueError as exc:
                await Actor.fail(status_message=f"Invalid input: {exc}")
                return
            except SentirixError as exc:
                await Actor.fail(status_message=f"Upstream data query failed: {exc}")
                return

        await Actor.set_status_message(f"Done. Retrieved {total} Amazon keyword intelligence record(s).")
