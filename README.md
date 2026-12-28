# Sentirix.ai — Official Apify Actors

Official Apify Actors powered by **[Sentirix.ai](https://sentirix.ai)** managed Amazon & e-commerce structured data infrastructure (`POST https://api.sentirix.ai/query` & [`sentirix-data`](https://pypi.org/project/sentirix-data/) Python SDK).

Unlike fragile browser-based tools that break on CAPTCHAs or hit front-end pagination walls, Sentirix Actors query continuously maintained, pre-indexed structured commerce datasets with sub-second response times, zero proxy management, and strict schema contracts.

## Actors

| Folder (`Folder path`) | Actor Title | Underlying Datasets | PPE Event Name |
|---|---|---|---|
| [`amazon-reviews-archive`](./amazon-reviews-archive) | **Amazon Historical Reviews Archive (2019+)** | `product_review` | `review-item` |
| [`amazon-price-bsr-history`](./amazon-price-bsr-history) | **Amazon Price & BSR History Data (Keepa Alternative)** | `product_history` | `history-record` |
| [`amazon-product-catalog`](./amazon-product-catalog) | **Amazon Product Catalog, ASIN Details & Variants Data** | `product_search`, `product_detail`, `product_variant` | `product-item` |
| [`amazon-keyword-intelligence`](./amazon-keyword-intelligence) | **Amazon Keyword, ABA Trends, SERP & Reverse-ASIN Data** | `keyword`, `keyword_aba_trend`, `keyword_serp_result`, `product_keyword`, `keyword_alexa_question` | `keyword-item` |
| [`amazon-niche-insights`](./amazon-niche-insights) | **Amazon Niche & Category Insights Data (Opportunity Explorer)** | `niche`, `category_insight`, `category` | `insight-item` |

## Linking an Actor in Apify Console

Apify supports linking each Actor independently from this monorepo via **Folder path**:

1. In [Apify Console](https://console.apify.com/), go to **Actors → Create new → Link Git repository**.
2. Set **Git URL** to `https://github.com/Sentirix-AI/sentirix-apify-actors.git` (or SSH + Deploy Key if private), **Branch** to `main`, and **Folder path** to the Actor directory from the table above.
3. Under **Source → Environment variables**, add `SENTIRIX_API_KEY` (mark as **Secret**).
4. Click **Build**, run a test, then configure **Pay per event** with the Actor's PPE Event Name under **Publication → Monetization**.

## Links

- **Platform**: [https://sentirix.ai](https://sentirix.ai)
- **Data Catalog**: [https://sentirix.ai/data](https://sentirix.ai/data)
- **HTTP API Reference**: [https://sentirix.ai/api-reference](https://sentirix.ai/api-reference)
- **Native MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp)
- **Python SDK (`sentirix-data`)**: [https://github.com/Sentirix-AI/sentirix-python](https://github.com/Sentirix-AI/sentirix-python)

## License

MIT License — see [LICENSE](LICENSE).
