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

# Browser sites (needs the user's Mac: Claude desktop app open, built-in browser pane)

uae.businessesforsale.com, dubizzle, bxb.ae and aceelites.com refuse the cloud but load normally in the
desktop app's browser pane. They are read there; `scraper/fetch.py` then parses what was saved.
Do this only when `data/refreshed.json` shows `bfs_scrape_1_businessesforsale.json` older than 6 days.

B1. Load the built-in browser tools (ToolSearch "mcp__remote-devices__Claude_Browser__", max 30). If they cannot reach the computer, stop: the next run tries again.
B2. For each site in `browser/sites.json`: open its `open` page in a tab (preview_start). If it shows a human check, an error or a sign-in page, skip that site and say so (never sign in, never try to get past a check).
    Run with javascript_tool: the whole of `browser/harvest.js`, then
    `await __harvest({file: "harvest_<site>_list_<RUN_DATE>.json", list: <its list>})`, or for bxb `{file: "harvest_bxb_list_<RUN_DATE>.json", urls: [...], keep: "raw"}`.
B3. The files land in the user's ~/Downloads. Stage every `harvest_*_<RUN_DATE>.json` there with device_stage_files and copy them into one folder, e.g. `harvest/`.
B4. `HARVEST_DIR=harvest python3 scraper/fetch.py data --sites=bfs_com,dubizzle,bxb,aceelites` -> `data/needed_urls.json` lists the new listing pages, grouped by site address.
B5. For each address in needed_urls.json: open a page of that same address (dubizzle: the city's /classified/business-industrial/businesses-for-sale/ page), paste harvest.js, then
    `await __harvest({file: "harvest_<host>_details_<RUN_DATE>.json", urls: [...], keep: <the site's detail_keep>})`. Stage these too.
    A download can be held back by the browser (a save prompt): what is missing is simply fetched on the next run.
B6. Run B4 again (it now reads the details), then do steps 2-7 above with `HARVEST_DIR=harvest` set on step 2 as well, so the browser sites are refreshed with the rest.
