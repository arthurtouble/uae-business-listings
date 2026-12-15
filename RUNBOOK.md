# Weekly refresh (run by a scheduled task in the cloud, no one watching)

Sheet: https://claude.ai/artifact/FXCoeFdxgdumsWto2GNbay (slug 75978767-7813-4ad7-8581-e501857a3d52), workbook node 6a44cec2-4ade, tab "All listings (clean)".

1. `pip install --break-system-packages -r requirements.txt`
2. `python3 scraper/fetch.py data` (~10 min). Sites that block the cloud keep last week's file; `data/fetch_log.txt` says what happened.
   Known to block cloud access (Dec 2026): uae.businessesforsale.com, dubizzle, bxb.ae, aceelites. Do not try to get around a block.
3. `RUN_DATE=$(date +%F) DATA_DIR=data AI_DIR=ai OUT_DIR=out STATE_FILE=state/listings.json python3 scraper/clean.py` (mkdir out first).
4. `python3 scraper/ai_todo.py out ai` -> `out/ai_todo.jsonl`. For each line, read `text` and write one JSON line to `ai/out_<RUN_DATE>.jsonl`:
   `{"id", "revenue_aed_yr", "net_profit_aed_yr", "ebitda_aed_yr", "operating_costs_aed_yr", "rent_aed_yr", "size_sqft", "staff", "year_est", "branches", "notes"}`.
   Annual AED figures only, as the text states them (monthly x12; USD x3.6725); null when not stated; never guess. Then run step 3 again.
5. Replace the sheet tab (Claude Docs connector, engine "workbook", node above):
   upload `out/clean_listings.xlsx` as an asset of the sheet -> applyEdits renameSheet "All listings (clean)" -> "old clean"
   -> importFile (opId `weekly-<RUN_DATE>`) -> applyEdits: deleteSheet "old clean"; formatCells A1:BK1 bold + fill #f3f3f3;
   setCellTable A:BK header row 1; setSheetSettings lastFrozenRow 1, lastFrozenColumn A; widths A 300, B:F 150, G:AF 110, AG 380, AH:BK 180.
   Read A1:AF3 to check the formulas compute.
6. `git add -A && git commit -m "Weekly refresh <RUN_DATE>" && git push`. Never commit seller names, phones or emails.
7. Report: listings total, new this week, removed (out/removed_this_week.json), price changes, sites not refreshed.
