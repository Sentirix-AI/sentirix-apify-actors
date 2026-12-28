"""Apify Actor: Amazon Niche & Category Insights Data powered by Sentirix.ai."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

from apify import Actor
from sentirix import AsyncSentirixClient, Filter, SentirixError, eq, in_, like

EVENT_INSIGHT_ITEM = "insight-item"
SUPPORTED_MODES = frozenset({"niche", "category_insight", "category_tree"})
SUPPORTED_MARKETS = frozenset({"us", "uk", "de"})
LOOKUP_CHUNK_SIZE = 20
PUSH_BATCH_SIZE = 25

NICHE_SUMMARY_COLUMNS = (
    "niche_name",
    "demand",
    "product_count",
    "brand_count",
    "sponsored_products_percentage",
    "prime_products_percentage",
    "top5_products_click_share",
    "top5_brand_click_share",
    "top20_products_click_share",
    "top20_brand_click_share",
    "minimum_price",
    "maximum_price",
    "avg_price",
    "avg_price_t360",
    "return_rate_t360",
    "search_volume_t90",
    "search_volume_t360",
    "search_volume_growth_t90",
    "search_volume_growth_t180",
    "search_volume_growth_t360",
    "minimum_units_sold_t90",
    "maximum_units_sold_t90",
    "minimum_units_sold_t360",
    "maximum_units_sold_t360",
    "minimum_average_units_sold_t360",
    "maximum_average_units_sold_t360",
)

NICHE_DETAIL_COLUMNS = (*NICHE_SUMMARY_COLUMNS, "top_product", "search_terms", "trends")

CATEGORY_INSIGHT_COLUMNS = (
    "category_id",
    "asin_count",
    "new_asin_count",
    "avg_seller_count",
    "avg_ad_spend_per_click",
    "median_ad_spend_per_click",
    "top_product_ad_spend_per_click",
    "new_brand_count",
    "sales_t30",
    "sales_t30_growth",
    "revenue_t30",
    "revenue_t30_growth",
    "click_count_t30",
    "click_count_t30_growth",
    "search_volume_t30",
    "search_volume_t30_growth",
    "glance_views_t30",
    "glance_views_t30_growth",
    "trends",
)

CATEGORY_BASE_COLUMNS = ("category_id", "category_name", "category_path", "sub_categorys")

_ASIN_EXACT_RE = re.compile(r"^[A-Z0-9]{10}$")
_ASIN_URL_RE = re.compile(
    r"(?:/dp/|/gp/product/|/product-reviews/|/ASIN/|asin=)([A-Z0-9]{10})(?:[/?&#]|$)",
    re.IGNORECASE,
)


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


def build_niche_filters(actor_input: Mapping[str, Any]) -> list[Filter]:
    """Build required lookup filters for the niche table (at least one of nicheName/asins/searchTerms)."""
    filters: list[Filter] = []
    niche_name = actor_input.get("nicheName")
    if isinstance(niche_name, str) and niche_name.strip():
        filters.append(like("niche_name", niche_name.strip()))

    raw_asins = actor_input.get("asins")
    if isinstance(raw_asins, list) and raw_asins:
        asins = parse_asins(raw_asins)
        if asins:
            filters.append(
                eq("top_product.asin", asins[0])
                if len(asins) == 1
                else in_("top_product.asin", asins)
            )

    search_terms = parse_strings(actor_input.get("searchTerms"))
    if search_terms:
        filters.append(
            eq("search_terms.search_term", search_terms[0])
            if len(search_terms) == 1
            else in_("search_terms.search_term", search_terms)
        )

    if not filters:
        raise ValueError(
            "niche mode requires at least one of 'nicheName', 'asins', or 'searchTerms'"
        )
    return filters


async def flush_batch(batch: list[dict[str, Any]]) -> tuple[int, bool]:
    if not batch:
        return 0, False
    charge_result = await Actor.push_data(batch, charged_event_name=EVENT_INSIGHT_ITEM)
    charged = getattr(charge_result, "charged_count", len(batch))
    limit_reached = bool(getattr(charge_result, "event_charge_limit_reached", False))
    pushed = charged if isinstance(charged, int) else len(batch)
    batch.clear()
    return pushed, limit_reached


async def run_niche_insights(
    actor_input: Mapping[str, Any],
    *,
    client: AsyncSentirixClient,
) -> int:
    """Query Opportunity Explorer niches, 24-month Category Insights, or category hierarchies."""
    mode = str(actor_input.get("mode") or "niche").strip().lower()
    if mode not in SUPPORTED_MODES:
        raise ValueError(
            f"Unsupported mode {mode!r}; expected one of: niche, category_insight, category_tree"
        )

    market = str(actor_input.get("market") or "us").strip().lower()
    if market not in SUPPORTED_MARKETS:
        raise ValueError(f"Unsupported market {market!r}; expected one of: us, uk, de")
    if mode in ("niche", "category_insight") and market != "us":
        raise ValueError(f"{mode} mode currently supports market='us' only")

    if mode == "niche":
        filters = build_niche_filters(actor_input)
        max_items = int(actor_input.get("maxItems") or 20)
        if not 1 <= max_items <= 500:
            raise ValueError("maxItems must be between 1 and 500")
        include_details = bool(actor_input.get("includeNicheDetails", True))
        columns = NICHE_DETAIL_COLUMNS if include_details else NICHE_SUMMARY_COLUMNS

        total_pushed = 0
        batch: list[dict[str, Any]] = []
        async for row in client.iter_query(
            table="niche",
            market=market,
            columns=columns,
            filters=filters,
            page_size=min(20, max_items),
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

    category_ids = parse_strings(actor_input.get("categoryIds"))
    if not category_ids:
        raise ValueError(f"{mode} mode requires a non-empty 'categoryIds' array")

    if mode == "category_insight":
        total_pushed = 0
        for start in range(0, len(category_ids), LOOKUP_CHUNK_SIZE):
            chunk = category_ids[start : start + LOOKUP_CHUNK_SIZE]
            cat_filter = eq("category_id", chunk[0]) if len(chunk) == 1 else in_("category_id", chunk)
            resp = await client.query(
                table="category_insight",
                market=market,
                columns=CATEGORY_INSIGHT_COLUMNS,
                filters=[cat_filter],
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

    # category_tree mode
    include_bestsellers = bool(actor_input.get("includeBestsellers", False))
    include_new_releases = bool(actor_input.get("includeNewReleases", False))
    ranking_limit = int(actor_input.get("rankingProductLimit") or 20)
    if not 1 <= ranking_limit <= 100:
        raise ValueError("rankingProductLimit must be between 1 and 100")

    columns_list = list(CATEGORY_BASE_COLUMNS)
    extra_filters: list[Filter] = []
    if include_bestsellers:
        columns_list.append("bestseller")
        extra_filters.append(eq("bestseller.product_limit", ranking_limit))
    if include_new_releases:
        columns_list.append("newrelease")
        extra_filters.append(eq("newrelease.product_limit", ranking_limit))

    total_pushed = 0
    for start in range(0, len(category_ids), LOOKUP_CHUNK_SIZE):
        chunk = category_ids[start : start + LOOKUP_CHUNK_SIZE]
        cat_filter = eq("category_id", chunk[0]) if len(chunk) == 1 else in_("category_id", chunk)
        resp = await client.query(
            table="category",
            market=market,
            columns=columns_list,
            filters=[cat_filter, *extra_filters],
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
                total = await run_niche_insights(actor_input, client=client)
            except ValueError as exc:
                await Actor.fail(status_message=f"Invalid input: {exc}")
                return
            except SentirixError as exc:
                await Actor.fail(status_message=f"Upstream data query failed: {exc}")
                return

        await Actor.set_status_message(
            f"Done. Retrieved {total} Amazon niche / category insight record(s)."
        )
