"""Apify Actor: Amazon Product Catalog, ASIN Details & Variants Data powered by Sentirix.ai."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

from apify import Actor
from sentirix import AsyncSentirixClient, Filter, SentirixError, eq, gte, in_, like, lte

EVENT_PRODUCT_ITEM = "product-item"
SUPPORTED_MODES = frozenset({"search", "detail", "variants"})
SUPPORTED_MARKETS = frozenset({"us", "uk", "de"})
SUPPORTED_SORT_FIELDS = frozenset(
    {
        "fba_fee",
        "listed_date",
        "month_sales",
        "price",
        "rating",
        "rating_count",
        "referral_fee_percent",
        "root_category_rank",
        "video_count",
    }
)
PUSH_BATCH_SIZE = 50
DETAIL_CHUNK_SIZE = 20

SEARCH_COLUMNS = (
    "asin",
    "parent_asin",
    "title",
    "brand",
    "price",
    "rating",
    "rating_count",
    "month_sales",
    "bsr",
    "root_category",
    "root_category_rank",
    "category_path",
    "fba_fee",
    "referral_fee_percent",
    "shipping_method",
    "seller_country",
    "seller_id",
    "seller_name",
    "listed_date",
    "aplus",
    "video_count",
    "images",
    "package_size",
    "sku_option",
)

DETAIL_COLUMNS = (
    "asin",
    "parent_asin",
    "title",
    "brand",
    "price",
    "rating",
    "rating_count",
    "rating_star_distribution",
    "rating_count_incr_t30",
    "month_sales",
    "listing_month_sales",
    "variant_count",
    "bsr",
    "root_category",
    "root_category_rank",
    "category_path",
    "fba_fee",
    "referral_fee_percent",
    "shipping_method",
    "seller_country",
    "seller_id",
    "seller_name",
    "listed_date",
    "aplus",
    "video_count",
    "images",
    "package_size",
    "sku_option",
    "highlight",
    "features",
    "description",
)

VARIANT_COLUMNS = ("asin", "parent_asin", "variant_count", "variants")

_ASIN_EXACT_RE = re.compile(r"^[A-Z0-9]{10}$")
_ASIN_URL_RE = re.compile(
    r"(?:/dp/|/gp/product/|/product-reviews/|/ASIN/|asin=)([A-Z0-9]{10})(?:[/?&#]|$)",
    re.IGNORECASE,
)


def extract_asin(raw: str) -> str | None:
    cleaned = raw.strip()
    if not cleaned:
        return None
    upper = cleaned.upper()
    if _ASIN_EXACT_RE.match(upper):
        return upper
    match = _ASIN_URL_RE.search(cleaned)
    if match:
        return match.group(1).upper()
    return None


def parse_asins(raw_items: Sequence[Any]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        if not isinstance(item, str):
            continue
        asin = extract_asin(item)
        if asin and asin not in seen:
            seen.add(asin)
            out.append(asin)
    return out


def build_search_filters(actor_input: Mapping[str, Any]) -> list[Filter]:
    """Construct validated product_search filters from Actor input."""
    filters: list[Filter] = []
    if actor_input.get("query"):
        filters.append(like("title", str(actor_input["query"]).strip()))
    if actor_input.get("brand"):
        filters.append(like("brand", str(actor_input["brand"]).strip()))
    if actor_input.get("categoryId"):
        filters.append(eq("category_path.id", str(actor_input["categoryId"]).strip()))

    min_price = actor_input.get("minPrice")
    max_price = actor_input.get("maxPrice")
    if min_price is not None:
        filters.append(gte("price", float(min_price)))
    if max_price is not None:
        filters.append(lte("price", float(max_price)))
    if min_price is not None and max_price is not None and float(min_price) > float(max_price):
        raise ValueError("minPrice cannot exceed maxPrice")

    min_rating = actor_input.get("minRating")
    if min_rating is not None:
        rating_val = float(min_rating)
        if not 0 <= rating_val <= 5:
            raise ValueError("minRating must be between 0 and 5")
        filters.append(gte("rating", rating_val))

    min_sales = actor_input.get("minMonthlySales")
    if min_sales is not None:
        sales_val = int(min_sales)
        if sales_val < 0:
            raise ValueError("minMonthlySales cannot be negative")
        filters.append(gte("month_sales", sales_val))

    if actor_input.get("shippingMethod"):
        filters.append(eq("shipping_method", str(actor_input["shippingMethod"]).strip().upper()))

    return filters


async def flush_batch(batch: list[dict[str, Any]]) -> tuple[int, bool]:
    if not batch:
        return 0, False
    charge_result = await Actor.push_data(batch, charged_event_name=EVENT_PRODUCT_ITEM)
    charged = getattr(charge_result, "charged_count", len(batch))
    limit_reached = bool(getattr(charge_result, "event_charge_limit_reached", False))
    pushed = charged if isinstance(charged, int) else len(batch)
    batch.clear()
    return pushed, limit_reached


async def run_product_catalog(
    actor_input: Mapping[str, Any],
    *,
    client: AsyncSentirixClient,
) -> int:
    """Execute product search, full ASIN detail lookup, or child variants lookup."""
    mode = str(actor_input.get("mode") or "search").strip().lower()
    if mode not in SUPPORTED_MODES:
        raise ValueError(f"Unsupported mode {mode!r}; expected one of: search, detail, variants")

    market = str(actor_input.get("market") or "us").strip().lower()
    if market not in SUPPORTED_MARKETS:
        raise ValueError(f"Unsupported market {market!r}; expected one of: us, uk, de")

    if mode == "search":
        filters = build_search_filters(actor_input)
        max_items = int(actor_input.get("maxItems") or 50)
        if not 1 <= max_items <= 5000:
            raise ValueError("maxItems must be between 1 and 5000")

        sort_by = str(actor_input.get("sortBy") or "month_sales").strip()
        sort_order = str(actor_input.get("sortOrder") or "desc").strip().lower()
        if sort_by not in SUPPORTED_SORT_FIELDS:
            raise ValueError(f"Unsupported sortBy: {sort_by!r}")
        if sort_order not in ("asc", "desc"):
            raise ValueError(f"Unsupported sortOrder: {sort_order!r}")

        total_pushed = 0
        batch: list[dict[str, Any]] = []
        async for row in client.iter_query(
            table="product_search",
            market=market,
            columns=SEARCH_COLUMNS,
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

    raw_asins = actor_input.get("asins")
    if not isinstance(raw_asins, list) or not raw_asins:
        raise ValueError(f"Mode {mode!r} requires a non-empty 'asins' array")
    asins = parse_asins(raw_asins)
    if not asins:
        raise ValueError("No valid 10-character Amazon ASINs found in 'asins'")

    table = "product_detail" if mode == "detail" else "product_variant"
    columns = (
        (*DETAIL_COLUMNS, "insight")
        if mode == "detail" and bool(actor_input.get("includeReviewInsight"))
        else (DETAIL_COLUMNS if mode == "detail" else VARIANT_COLUMNS)
    )

    total_pushed = 0
    for start in range(0, len(asins), DETAIL_CHUNK_SIZE):
        chunk = asins[start : start + DETAIL_CHUNK_SIZE]
        asin_filter = eq("asin", chunk[0]) if len(chunk) == 1 else in_("asin", chunk)
        resp = await client.query(
            table=table,
            market=market,
            columns=columns,
            filters=[asin_filter],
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
                total = await run_product_catalog(actor_input, client=client)
            except ValueError as exc:
                await Actor.fail(status_message=f"Invalid input: {exc}")
                return
            except SentirixError as exc:
                await Actor.fail(status_message=f"Upstream data query failed: {exc}")
                return

        await Actor.set_status_message(f"Done. Retrieved {total} Amazon product record(s).")
