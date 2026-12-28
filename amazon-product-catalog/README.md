# Amazon Product Catalog, ASIN Details & Variants Data

Query **500M+ structured Amazon products, full ASIN details (pricing, BSR, FBA fees, bullets, seller metadata), and parent-child SKU variant families** across **US, UK, and DE** — powered by **[Sentirix.ai](https://sentirix.ai)**.

---

## Three Query Modes

1. **Product Catalog Search (`search`)**: Filter 500M+ listings by title keywords, brand, category node ID, price range, rating, monthly sales, and fulfillment method (`FBA`/`FBM`/`AMZ`), sorted by monthly sales, price, rating, BSR, or FBA fees.
2. **Full ASIN Details Lookup (`detail`)**: Retrieve comprehensive listing data including bullet points (`features`), `description`, star distribution, category breadcrumb, FBA fees, seller country, listing-wide monthly sales, and optional AI review summary (`includeReviewInsight`).
3. **Parent-Child SKU Variants (`variants`)**: Inspect every child variation ASIN under a parent listing with SKU attributes (`sku_option`) and per-variant monthly sales breakdown.

---

## Example Inputs

### Search Products

```json
{
  "mode": "search",
  "market": "us",
  "query": "wireless earbuds",
  "minRating": 4.4,
  "minMonthlySales": 500,
  "sortBy": "month_sales",
  "sortOrder": "desc",
  "maxItems": 50
}
```

### Lookup ASIN Details or Variants

```json
{
  "mode": "variants",
  "market": "uk",
  "asins": ["B0C3CKXFC7"]
}
```

---

## Billing

Pay-per-event pricing (`product-item`) charges 1 event per returned product / detail / variant family. Empty results and errors cost **$0**.

---

## Direct API, Python SDK & MCP Access

Powered by **[Sentirix.ai](https://sentirix.ai)**:
- **HTTP JSON API**: [https://sentirix.ai/api-reference/product_search](https://sentirix.ai/api-reference/product_search)
- **Python SDK**: `pip install sentirix-data` ([GitHub](https://github.com/Sentirix-AI/sentirix-python))
- **Native MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp)
