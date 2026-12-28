# Amazon Historical Reviews Archive (2019+)

Retrieve **multi-year historical Amazon customer reviews continuously archived since 2019** across **US (`amazon.com`)**, **UK (`amazon.co.uk`)**, and **DE (`amazon.de`)** — powered by **[Sentirix.ai](https://sentirix.ai)** managed e-commerce data infrastructure.

---

## Why Use an Archived Data Index Instead of Live Scraping?

- **Beyond Front-End Pagination Limits**: Amazon front-end pages restrict visible reviews per listing. Sentirix maintains a continuously archived corpus of **1B+ structured historical reviews since 2019**.
- **Zero Proxy or CAPTCHA Failures**: No headless browsers, no residential proxy burn, no broken HTML selectors. Runs on minimal `128MB` memory with sub-second API responses.
- **Precision Filtering & Sorting**: Filter directly on the server by **star rating (`minStar` / `maxStar`)**, **date range (`startDate` / `endDate`)**, and **word count (`minWordCount`)**, and sort by date, rating, or length.
- **Pay Only for Delivered Reviews**: Pay-per-event pricing charges only for actual reviews returned (`review-item`). Empty results and upstream errors cost **$0**.

---

## Input Parameters

| Field | Type | Required | Description |
|---|---|---|---|
| `asins` | `string[]` | Yes | 1–100 Amazon ASINs (e.g. `B0C8M8JVMC`) or Amazon product URLs (ASINs are extracted & deduplicated automatically). |
| `market` | `string` | No | Marketplace code: `us` (default), `uk`, or `de`. |
| `maxReviewsPerAsin` | `integer` | No | Maximum archived reviews to return per ASIN (`1`–`10000`, default `200`). |
| `minStar` | `integer` | No | Minimum star rating (`1`–`5`). |
| `maxStar` | `integer` | No | Maximum star rating (`1`–`5`). Set to `3` for negative review / VoC defect analysis. |
| `startDate` | `string` | No | Earliest review date (`YYYY-MM-DD`, inclusive). |
| `endDate` | `string` | No | Latest review date (`YYYY-MM-DD`, inclusive). |
| `minWordCount` | `integer` | No | Minimum review body word count (e.g. `30` for detailed feedback). |
| `sortBy` | `string` | No | Sort column: `review_date` (default), `review_star`, or `review_word_count`. |
| `sortOrder` | `string` | No | Sort direction: `desc` (default) or `asc`. |

### Example Input

```json
{
  "asins": ["B0C8M8JVMC"],
  "market": "us",
  "maxReviewsPerAsin": 200,
  "minStar": 1,
  "maxStar": 3,
  "startDate": "2024-01-01",
  "sortBy": "review_date",
  "sortOrder": "desc"
}
```

---

## Output Format

Each dataset item represents one structured customer review, ready for export as **JSON, CSV, Excel, or Parquet**:

```json
{
  "market": "us",
  "asin": "B0C8M8JVMC",
  "review_id": "R1EXAMPLE987654",
  "review_date": "2025-11-18",
  "review_star": 2,
  "review_title": "Battery drains faster after 3 months",
  "review_content": "Sound quality is solid out of the box, but after three months of daily commuting the right earbud drops from 100% to 20% in under an hour.",
  "review_word_count": 29
}
```

---

## Common Use Cases

- **Voice of Customer (VoC) & Defect Mining**: Pull multi-year 1–3 star reviews to quantify recurring product defects before designing V2 hardware.
- **Competitor Sentiment Benchmarking**: Compare long-term review trends across competing ASINs over 2019–2026.
- **LLM / RAG Enrichment**: Feed clean, schema-validated review corpora directly into AI evaluation or summarization pipelines.

---

## Need Direct API, Python SDK, or Native MCP Access?

This Actor is powered by **[Sentirix.ai](https://sentirix.ai)**, which covers **14 structured Amazon datasets** (500M+ products, 1B+ historical reviews, 10B+ daily price & BSR history points, keyword ABA trends, SERP, and Opportunity Explorer niches):

- **Direct HTTP JSON API**: [https://sentirix.ai/api-reference](https://sentirix.ai/api-reference) (`POST https://api.sentirix.ai/query`)
- **Official Python SDK**: `pip install sentirix-data` ([GitHub](https://github.com/Sentirix-AI/sentirix-python))
- **Native Streamable HTTP MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp) (for Claude Desktop, Cursor, and AI agents)
- **Data Catalog**: [https://sentirix.ai/data](https://sentirix.ai/data)
