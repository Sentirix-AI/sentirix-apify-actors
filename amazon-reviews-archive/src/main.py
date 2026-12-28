"""Apify Actor: Amazon Historical Reviews Archive (2019+) powered by Sentirix.ai."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

from apify import Actor
from sentirix import AsyncSentirixClient, Filter, SentirixError, eq, gte, lte

EVENT_REVIEW_ITEM = "review-item"
SUPPORTED_MARKETS = frozenset({"us", "uk", "de"})
SUPPORTED_SORT_FIELDS = frozenset({"review_date", "review_star", "review_word_count"})
SUPPORTED_SORT_ORDERS = frozenset({"asc", "desc"})
DEFAULT_PAGE_SIZE = 100
PUSH_BATCH_SIZE = 50

REVIEW_COLUMNS = (
    "asin",
    "review_id",
    "review_title",
    "review_date",
    "review_star",
    "review_content",
    "review_word_count",
)

_ASIN_EXACT_RE = re.compile(r"^[A-Z0-9]{10}$")
_ASIN_URL_RE = re.compile(
    r"(?:/dp/|/gp/product/|/product-reviews/|/ASIN/|asin=)([A-Z0-9]{10})(?:[/?&#]|$)",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def extract_asin(raw: str) -> str | None:
    """Extract a normalized 10-character uppercase ASIN from a raw code or Amazon URL."""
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
    """Extract and deduplicate valid ASINs while preserving input order."""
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


def build_review_filters(asin: str, actor_input: Mapping[str, Any]) -> list[Filter]:
    """Construct validated Sentirix product_review filters from Actor input."""
    filters: list[Filter] = [eq("asin", asin)]

    min_star = actor_input.get("minStar")
    max_star = actor_input.get("maxStar")
    if min_star is not None:
        min_star_int = int(min_star)
        if not 1 <= min_star_int <= 5:
            raise ValueError("minStar must be between 1 and 5")
        filters.append(gte("review_star", min_star_int))
    if max_star is not None:
        max_star_int = int(max_star)
        if not 1 <= max_star_int <= 5:
            raise ValueError("maxStar must be between 1 and 5")
        filters.append(lte("review_star", max_star_int))
    if min_star is not None and max_star is not None and int(min_star) > int(max_star):
        raise ValueError("minStar cannot exceed maxStar")

    start_date = actor_input.get("startDate")
    end_date = actor_input.get("endDate")
    if start_date:
        start_str = str(start_date).strip()
        if not _DATE_RE.match(start_str):
            raise ValueError("startDate must match YYYY-MM-DD")
        filters.append(gte("review_date", start_str))
    if end_date:
        end_str = str(end_date).strip()
        if not _DATE_RE.match(end_str):
            raise ValueError("endDate must match YYYY-MM-DD")
        filters.append(lte("review_date", end_str))
    if start_date and end_date and str(start_date).strip() > str(end_date).strip():
        raise ValueError("startDate cannot be after endDate")

    min_word_count = actor_input.get("minWordCount")
    if min_word_count is not None:
        min_words = int(min_word_count)
        if min_words < 1:
            raise ValueError("minWordCount must be at least 1")
        filters.append(gte("review_word_count", min_words))

    return filters


def resolve_sort(actor_input: Mapping[str, Any]) -> dict[str, Any]:
    """Build single-field sort map for product_review."""
    sort_by = str(actor_input.get("sortBy") or "review_date").strip()
    sort_order = str(actor_input.get("sortOrder") or "desc").strip().lower()
    if sort_by not in SUPPORTED_SORT_FIELDS:
        raise ValueError(f"Unsupported sortBy: {sort_by!r}")
    if sort_order not in SUPPORTED_SORT_ORDERS:
        raise ValueError(f"Unsupported sortOrder: {sort_order!r}")
    return {sort_by: sort_order}


async def flush_batch(batch: list[dict[str, Any]]) -> tuple[int, bool]:
    """Push rows to the default dataset with atomic Apify PPE charging.

    Returns ``(pushed_count, limit_reached)``. Never charges on empty batches.
    """
    if not batch:
        return 0, False

    charge_result = await Actor.push_data(batch, charged_event_name=EVENT_REVIEW_ITEM)
    charged_count = getattr(charge_result, "charged_count", len(batch))
    limit_reached = bool(getattr(charge_result, "event_charge_limit_reached", False))
    pushed = charged_count if isinstance(charged_count, int) else len(batch)
    batch.clear()
    return pushed, limit_reached


async def run_reviews_archive(
    actor_input: Mapping[str, Any],
    *,
    client: AsyncSentirixClient,
) -> int:
    """Query archived reviews for all requested ASINs and push charged rows to Apify."""
    raw_asins = actor_input.get("asins")
    if not isinstance(raw_asins, list) or not raw_asins:
        raise ValueError("Input must include a non-empty 'asins' array")

    asins = parse_asins(raw_asins)
    if not asins:
        raise ValueError("No valid 10-character Amazon ASINs found in 'asins'")

    market = str(actor_input.get("market") or "us").strip().lower()
    if market not in SUPPORTED_MARKETS:
        raise ValueError(f"Unsupported market {market!r}; expected one of: us, uk, de")

    max_per_asin = int(actor_input.get("maxReviewsPerAsin") or 200)
    if not 1 <= max_per_asin <= 10000:
        raise ValueError("maxReviewsPerAsin must be between 1 and 10000")

    sort_spec = resolve_sort(actor_input)
    total_pushed = 0

    for asin in asins:
        filters = build_review_filters(asin, actor_input)
        Actor.log.info(
            "Querying archived reviews for ASIN=%s market=%s max=%d",
            asin,
            market,
            max_per_asin,
        )

        batch: list[dict[str, Any]] = []
        asin_count = 0

        try:
            async for row in client.iter_query(
                table="product_review",
                market=market,
                columns=REVIEW_COLUMNS,
                filters=filters,
                sort=sort_spec,
                page_size=min(DEFAULT_PAGE_SIZE, max_per_asin),
                max_rows=max_per_asin,
            ):
                enriched = {"market": market, **row}
                batch.append(enriched)
                if len(batch) >= PUSH_BATCH_SIZE:
                    pushed, limit_reached = await flush_batch(batch)
                    total_pushed += pushed
                    asin_count += pushed
                    if limit_reached:
                        Actor.log.info(
                            "Maximum charge budget reached after %d reviews; stopping cleanly.",
                            total_pushed,
                        )
                        return total_pushed
        except SentirixError as exc:
            # Flush already-fetched valid rows before reporting failure; never charge for failed pages.
            if batch:
                pushed, _ = await flush_batch(batch)
                total_pushed += pushed
                asin_count += pushed
            Actor.log.error(
                "Sentirix API error for ASIN=%s (code=%s status=%s request_id=%s): %s",
                asin,
                exc.code,
                exc.status_code,
                exc.request_id,
                exc.message,
            )
            raise

        if batch:
            pushed, limit_reached = await flush_batch(batch)
            total_pushed += pushed
            asin_count += pushed
            if limit_reached:
                Actor.log.info(
                    "Maximum charge budget reached after %d reviews; stopping cleanly.",
                    total_pushed,
                )
                return total_pushed

        Actor.log.info("Completed ASIN=%s: pushed %d reviews", asin, asin_count)

    return total_pushed


async def main() -> None:
    """Actor entrypoint."""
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
                total = await run_reviews_archive(actor_input, client=client)
            except ValueError as exc:
                await Actor.fail(status_message=f"Invalid input: {exc}")
                return
            except SentirixError as exc:
                await Actor.fail(status_message=f"Upstream data query failed: {exc}")
                return

        await Actor.set_status_message(f"Done. Retrieved {total} archived Amazon reviews.")
