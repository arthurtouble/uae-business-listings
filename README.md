# UAE businesses for sale

Weekly scrape of UAE business-for-sale listing sites, cleaned and de-duplicated into one table.

- `scraper/fetch.py DATA_DIR [--sites=a,b]` - downloads search pages and new listing pages into `data/` (keeps pages it already has).
- `ai/out_*.jsonl` - figures read from listing descriptions (revenue, profit etc.), keyed by listing URL.
- `scraper/clean.py` - builds `clean_listings.xlsx` / `.csv` from `data/` + `ai/`. Env: `DATA_DIR`, `AI_DIR`, `OUT_DIR`, `STATE_FILE`, `RUN_DATE`.
- `state/listings.json` - first seen / last seen / price history per listing URL.

Seller names, phone numbers and emails are never stored.
