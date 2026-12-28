# Sentirix.ai — Official Apify Actors

Official Apify Actors powered by **[Sentirix.ai](https://sentirix.ai)** managed Amazon & e-commerce structured data infrastructure (`POST https://api.sentirix.ai/query` & [`sentirix-data`](https://pypi.org/project/sentirix-data/) Python SDK).

Unlike fragile browser scrapers that break on CAPTCHAs or hit front-end pagination walls, Sentirix Actors query continuously maintained, pre-indexed structured commerce datasets with sub-second response times, zero proxy management, and strict schema contracts.

## Actors

| Folder | Actor Title | Underlying Dataset | Highlights |
|---|---|---|---|
| [`amazon-reviews-archive`](./amazon-reviews-archive) | **Amazon Historical Reviews Archive (2019+)** | `product_review` | Query 1B+ multi-year Amazon customer reviews archived since 2019 across US, UK, and DE with star rating, date range, and word count filters. |

## Linking an Actor in Apify Console

Apify supports linking individual Actors directly from a monorepo via **Folder path**:

1. In [Apify Console](https://console.apify.com/), go to **Actors → Create new → Link Git repository**.
2. Set **Git URL** to `https://github.com/Sentirix-AI/sentirix-apify-actors`, **Branch** to `main`, and **Folder path** to `amazon-reviews-archive`.
3. Under **Source → Environment variables**, add `SENTIRIX_API_KEY` (mark as **Secret**).
4. Click **Build**, run a quick test, then configure **Pay per event** (`review-item`) under **Publication → Monetization**.

## Links

- **Platform**: [https://sentirix.ai](https://sentirix.ai)
- **Data Catalog**: [https://sentirix.ai/data](https://sentirix.ai/data)
- **HTTP API Reference**: [https://sentirix.ai/api-reference](https://sentirix.ai/api-reference)
- **Native MCP Server**: [https://sentirix.ai/mcp](https://sentirix.ai/mcp)
- **Python SDK (`sentirix-data`)**: [https://github.com/Sentirix-AI/sentirix-python](https://github.com/Sentirix-AI/sentirix-python)

## License

MIT License — see [LICENSE](LICENSE).
