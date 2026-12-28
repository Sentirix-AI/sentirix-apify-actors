# Amazon Keyword, ABA Trends, SERP & Reverse-ASIN Data

Access structured **Amazon keyword search volume, Brand Analytics (ABA) historical search rank trends, structured SERP snapshots, reverse-ASIN traffic keywords, and Rufus/Alexa buyer questions** — powered by **[Sentirix.ai](https://sentirix.ai)**.

---

## Five Query Modes

1. **Keyword Search & Metrics (`keyword_search`, US)**: Screen keywords by 90d/360d search volume, growth, clicks, CTR, CVR, orders, and monthly/weekly ABA rank with Top-3 ASINs.
2. **ABA Historical Trends (`aba_trend`, US/UK/DE)**: Retrieve monthly or weekly Amazon Brand Analytics search frequency rank history and Top-3 clicked/converted ASINs per period.
3. **Structured SERP Snapshots (`serp`, US/UK/DE)**: Get page-by-page organic and sponsored search results with ASINs, titles, ratings, and monthly sales.
4. **Reverse-ASIN Keywords (`reverse_asin`, US/UK/DE)**: Discover top organic and sponsored search terms driving traffic to any target ASIN.
5. **Rufus / Alexa Buyer Questions (`buyer_questions`, US/UK/DE)**: Extract real shopper questions, answers, follow-up prompts, and recommended ASINs for SEO and AI content strategy.

---

## Example Inputs

### ABA Historical Trend

```json
{
  "mode": "aba_trend",
  "market": "us",
  "keywords": ["wireless earbuds"],
  "reportType": "month",
  "startDate": "2025-01-01"
}
```

### Reverse-ASIN Traffic Keywords

```json
{
  "mode": "reverse_asin",
  "market": "us",
  "asins": ["B0C8M8JVMC"],
  "keywordsPerAsinLimit": 50
}
```

---

## Billing

Pay-per-event pricing (`keyword-item`) charges 1 event per returned keyword/ASIN record. Empty results and errors cost **$0**.

---

## Direct API, Python SDK & MCP Access

Powered by **[Sentirix.ai](https://sentirix.ai)**:
- **HTTP JSON API**: [https://sentirix.ai/api-reference/keyword](https://sentirix.ai/api-reference/keyword)
- **Python SDK**: `pip install sentirix-data` ([GitHub](https://github.com/Sentirix-AI/sentirix-python))
- **Native MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp)
