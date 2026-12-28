# Amazon Price & BSR History Data (Keepa Alternative)

Retrieve **10B+ daily Amazon historical price, Best Sellers Rank (BSR), rating, review count, and estimated sales time-series** across **US (`amazon.com`)**, **UK (`amazon.co.uk`)**, and **DE (`amazon.de`)** — powered by **[Sentirix.ai](https://sentirix.ai)** managed e-commerce data infrastructure.

---

## Highlights

- **Structured Daily Time-Series**: Clean calendar-aligned daily records covering price, rating, rating count, main/sub category BSR, variant sales, and listing-wide estimated sales.
- **Flexible Date Bounds**: Query any custom `YYYY-MM-DD` date range (`startDate` / `endDate`) or omit dates for the latest 3-month window.
- **Zero Proxy Overhead**: Queries pre-indexed time-series storage directly on `128MB` memory with `zstd` compression.
- **Pay Only for Delivered Records**: Pay-per-event pricing (`history-record`) charges 1 event per ASIN history returned. Empty results and errors cost **$0**.

---

## Input Parameters

| Field | Type | Required | Description |
|---|---|---|---|
| `asins` | `string[]` | Yes | 1–100 Amazon ASINs (e.g. `B0C8M8JVMC`) or Amazon product URLs. |
| `market` | `string` | No | Marketplace code: `us` (default), `uk`, or `de`. |
| `startDate` | `string` | No | Start date (`YYYY-MM-DD`, inclusive). |
| `endDate` | `string` | No | End date (`YYYY-MM-DD`, inclusive). |

### Example Input

```json
{
  "asins": ["B0C8M8JVMC"],
  "market": "us",
  "startDate": "2026-01-01",
  "endDate": "2026-03-31"
}
```

---

## Output Format

```json
{
  "market": "us",
  "asin": "B0C8M8JVMC",
  "granularity": "day",
  "points_count": 90,
  "latest_date": "2026-03-31",
  "latest_price": 29.99,
  "latest_bsr": 412,
  "history_data": [
    {
      "date": "2026-01-01",
      "price": 32.99,
      "rating": 4.6,
      "rating_count": 4820,
      "main_bestseller_rank": 518
    }
  ]
}
```

---

## Direct API, Python SDK & MCP Access

Powered by **[Sentirix.ai](https://sentirix.ai)**:
- **HTTP JSON API**: [https://sentirix.ai/api-reference/product_history](https://sentirix.ai/api-reference/product_history)
- **Python SDK**: `pip install sentirix-data` ([GitHub](https://github.com/Sentirix-AI/sentirix-python))
- **Native MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp)
