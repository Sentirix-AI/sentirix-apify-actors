# Amazon Niche & Category Insights Data (Opportunity Explorer)

Retrieve structured **Amazon Product Opportunity Explorer niches, 24-month Category Insights (sales, revenue, MoM growth, ad CPC, competition counts), and category trees with Best Sellers & Hot New Releases** — powered by **[Sentirix.ai](https://sentirix.ai)**.

---

## Three Query Modes

1. **Product Opportunity Explorer Niche (`niche`, US)**: Look up niches by `nicheName`, `asins`, or `searchTerms` to retrieve demand scores, click shares (Top-5 / Top-20 products & brands), price ranges, 90d/360d search volume & growth, return rates, top products, top search terms, and weekly trends.
2. **Category Market Insights (`category_insight`, US)**: Query any browse node ID for 30-day sales, revenue, clicks, search volume, glance views & MoM growth rates, 7-day competition metrics (ASIN count, new ASINs/brands, seller count, avg/median/top CPC), and a unified **24-month monthly trend series**.
3. **Category Tree & Rankings (`category_tree`, US/UK/DE)**: Retrieve full category breadcrumb paths, child subcategories, and optional Best Sellers / Hot New Releases product lists.

---

## Example Inputs

### Opportunity Explorer Niche Lookup

```json
{
  "mode": "niche",
  "market": "us",
  "nicheName": "wireless earbuds",
  "includeNicheDetails": true,
  "maxItems": 10
}
```

### 24-Month Category Insights

```json
{
  "mode": "category_insight",
  "market": "us",
  "categoryIds": ["3024148011"]
}
```

---

## Billing

Pay-per-event pricing (`insight-item`) charges 1 event per returned niche or category insight record. Empty results and errors cost **$0**.

---

## Direct API, Python SDK & MCP Access

Powered by **[Sentirix.ai](https://sentirix.ai)**:
- **HTTP JSON API**: [https://sentirix.ai/api-reference/niche](https://sentirix.ai/api-reference/niche) & [category_insight](https://sentirix.ai/api-reference/category_insight)
- **Python SDK**: `pip install sentirix-data` ([GitHub](https://github.com/Sentirix-AI/sentirix-python))
- **Native MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp)
