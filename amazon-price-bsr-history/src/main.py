"""Apify Actor: Amazon Price & BSR History Data powered by Sentirix.ai."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

from apify import Actor
from sentirix import AsyncSentirixClient, Filter, SentirixError, eq, gte, in_, lte

EVENT_HISTORY_RECORD = "history-record"
SUPPORTED_MARKETS = frozenset({"us", "uk", "de"})
ASIN_CHUNK_SIZE = 10
HISTORY_COLUMNS = ("asin", "granularity", "history_data")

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


def build_history_filters(asins: Sequence[str], actor_input: Mapping[str, Any]) -> list[Filter]:
    """Build validated Sentirix product_history filters for a batch of ASINs."""
    asin_filter = eq("asin", asins[0]) if len(asins) == 1 else in_("asin", list(asins))
    filters: list[Filter] = [asin_filter]

    start_date = actor_input.get("startDate")
    end_date = actor_input.get("endDate")
    if start_date:
        start_str = str(start_date).strip()
        if not _DATE_RE.match(start_str):
            raise ValueError("startDate must match YYYY-MM-DD")
        filters.append(gte("history_data.date", start_str))
    if end_date:
        end_str = str(end_date).strip()
        if not _DATE_RE.match(end_str):
            raise ValueError("endDate must match YYYY-MM-DD")
        filters.append(lte("history_data.date", end_str))
    if start_date and end_date and str(start_date).strip() > str(end_date).strip():
        raise ValueError("startDate cannot be after endDate")

    return filters


def enrich_history_row(market: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """Attach summary preview fields alongside the full daily history_data array."""
    history = row.get("history_data")
    points = history if isinstance(history, list) else []
    latest = points[-1] if points and isinstance(points[-1], Mapping) else {}
    return {
        "market": market,
        "asin": row.get("asin"),
        "granularity": row.get("granularity"),
        "points_count": len(points),
        "latest_date": latest.get("date"),
        "latest_price": latest.get("price"),
        "latest_bsr": latest.get("main_bestseller_rank"),
        "history_data": points,
    }


async def run_price_bsr_history(
    actor_input: Mapping[str, Any],
    *,
    client: AsyncSentirixClient,
) -> int:
    """Query daily price, BSR, rating, and sales history and push charged rows to Apify."""
    raw_asins = actor_input.get("asins")
    if not isinstance(raw_asins, list) or not raw_asins:
        raise ValueError("Input must include a non-empty 'asins' array")

    asins = parse_asins(raw_asins)
    if not asins:
        raise ValueError("No valid 10-character Amazon ASINs found in 'asins'")

    market = str(actor_input.get("market") or "us").strip().lower()
    if market not in SUPPORTED_MARKETS:
        raise ValueError(f"Unsupported market {market!r}; expected one of: us, uk, de")

    # Validate dates upfront before sending any upstream requests.
    build_history_filters(asins[:1], actor_input)

    total_pushed = 0
    for start in range(0, len(asins), ASIN_CHUNK_SIZE):
        chunk = asins[start : start + ASIN_CHUNK_SIZE]
        filters = build_history_filters(chunk, actor_input)
        Actor.log.info(
            "Querying price & BSR history for %d ASIN(s) in market=%s",
            len(chunk),
            market,
        )

        resp = await client.query(
            table="product_history",
            market=market,
            columns=HISTORY_COLUMNS,
            filters=filters,
            limit=len(chunk),
        )
        if not resp.data:
            continue

        enriched = [enrich_history_row(market, row) for row in resp.data]
        charge_result = await Actor.push_data(
            enriched,
            charged_event_name=EVENT_HISTORY_RECORD,
        )
        charged = getattr(charge_result, "charged_count", len(enriched))
        total_pushed += charged if isinstance(charged, int) else len(enriched)
        if getattr(charge_result, "event_charge_limit_reached", False):
            Actor.log.info("Maximum charge budget reached after %d records; stopping.", total_pushed)
            return total_pushed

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
                total = await run_price_bsr_history(actor_input, client=client)
            except ValueError as exc:
                await Actor.fail(status_message=f"Invalid input: {exc}")
                return
            except SentirixError as exc:
                await Actor.fail(status_message=f"Upstream data query failed: {exc}")
                return

        await Actor.set_status_message(
            f"Done. Retrieved historical price & BSR data for {total} ASIN(s)."
        )
