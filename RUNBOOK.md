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

# Browser sites (needs the user's Mac: Claude desktop app open, built-in browser pane). No downloads.

uae.businessesforsale.com, dubizzle, bxb.ae and aceelites.com refuse the cloud but load normally in the
desktop app's browser pane. The browser remembers what it saw last time (each site's localStorage), so it
returns only what changed, as the answer of a javascript_tool call. Nothing is saved to the user's Mac.
Do this only when data/refreshed.json shows bfs_scrape_1_businessesforsale.json older than 6 days.

B1. Load the built-in browser tools (ToolSearch "mcp__remote-devices__Claude_Browser__", max 30). If they cannot reach the computer, stop: the next run tries again.
B2. For each site, open its page in a tab (preview_start):
      bfs_com   https://uae.businessesforsale.com/emirates/search
      dubizzle  https://uae.dubizzle.com/classified/business-industrial/businesses-for-sale/
      bxb       https://app.bxb.ae/search/        (the bare domain goes to a sign-in page: never sign in)
      aceelites https://aceelites.com/city/dubai/
    If a page shows a human check, an error or a sign-in, skip that site and say so; never try to get past it.
    Run with javascript_tool: the whole of browser/collect.js, then `__start('c', () => __collect('<site>'))`,
    then `await __wait('c')` (repeat until it returns the result).
B3. Save the answer exactly as returned to browser/inbox/<site>.json (Write tool). It holds new listings, removed
    listings and price changes. If it says "no memory from last time", run `await __collect('<site>', {seed:true})`
    and note that this site's new listings since the last refresh may be missed this once.
B4. For the "new" listings, read their pages on the same site: `__start('d', () => __details('<site>', [urls]))`
    then `await __wait('d')`; for bxb use every URL in "new" (they are listing pages). Dubizzle listing pages are on
    city sites (dubai., abudhabi., sharjah., ajman., rak., alain., fujairah., uaq.dubizzle.com): open each city's
    /classified/business-industrial/businesses-for-sale/ page, paste collect.js again, and read that city's URLs there.
    Add the results to the inbox file as "details": [...]. Batches of about 15 URLs keep each answer small.
B5. `python3 scraper/browser_merge.py data browser/inbox <RUN_DATE>` folds the changes into the data files.
B6. Only after the data is committed (step 6 above), run `__commit('<site>')` on each site's tab so the browser
    remembers this run as "last time". If a run fails before that, the next run simply sees the same changes again.
Then do steps 2-7 above (fetch.py skips these 4 sites by itself).
