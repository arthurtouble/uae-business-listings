# Weekly refresh: prime property in Dubai and Abu Dhabi

Run on Mondays by a scheduled task, through the built-in browser pane of the Claude desktop app on the user's Mac. No one is
watching: ask nothing, never sign in, never try to get past a human check, captcha or block, save nothing on the Mac, never
contact an agent, seller or developer, and keep no seller details.

Brief (from the user, 24 Dec 2026): high-quality homes at a reasonable price, finished and off-plan, in Dubai and Abu Dhabi.
Prime, ideally waterfront or beachfront with open views, up to mansions, about $20M (AED 75M) each. Judge the price by what
buyers paid and what a serious cash buyer could negotiate, not by the asking price. Nothing distressed.

Sheet: https://claude.ai/artifact/VZ6BPRq1jRb4vSURqV8C8z (slug e73adff5-9fed-4e43-9098-06dad2aaedb3, workbook node 9ce61e9a-4b6d).
Tabs written here: "Homes to pursue" A:X, "Family estates" A:Y, "New projects" A:M, "Next 100 homes" A:V, "Read me" A2, A4 and A5. Tabs named "Old ..." are
hidden and no longer updated. Read the Claude Docs guide topic.sheets and topic.sheets-import first.

The browser tool answers within 45 seconds: `__start` long work, then ask `await __wait(name)`. A result over about 60 KB is saved
to a file that the answer names: copy that file into prime/out/, never retype it. End the turn with send_later (20 minutes) instead
of waiting in a loop.

1. Empty prime/out/ except homes.csv and ranked.json, which show last week's prices.
2. Property Finder: open https://www.propertyfinder.ae/en/search?c=1&l=1, paste prime/pf_prime.js, then
   `__start('prime', () => __primeRun())`. Check the result's log for unread pages. `__primeHomes()`, and save
   `__primeOut('homes', 0)` and on as homes_1.json, homes_2.json...
3. `__start('details', () => __primeDetails(__primePick()))`, saved the same way as details_1.json...
4. Abu Dhabi: open https://adrec.gov.ae/en/market-data, paste prime/adrec_collect.js, `__start('ad', () => __adrec(<18 months ago>,
   <today>))`, and save `__adOut(0)`, `__adOut(1800)`... as adrec_1.json...
   Dubai sales with who sold: open https://famproperties.com/transactions/sale, paste prime/fam_collect.js, `__start('fam', () => __fam())`
   (about 10 minutes, 2,550 sales on 26 Dec 2026), and save `__famOut(0)`, `__famOut(1500)`... as fam_1.json...
   Site inspections: on https://datadubai.ae read `/projects/<slug>.json` (`construction.inspections`) for each project in
   prime/built.csv, and update its percentage and date. Add any new unfinished pick. Abu Dhabi: search for ADREC's progress reports.
5. `AS_OF=<today> python3 prime/prime.py`. If homes or sales are far below 24 Dec 2026 (2,755 homes, 2,280 prime, 9,535 different Abu Dhabi sales), stop and
   report it instead of writing the Sheet.
6. Review prime/picks.json ([ad id, why, what to check]). Open every pick's ad. Replace those gone, sold or no longer good value from
   the top of ranked.json, after reading each new ad in full. A home asking 20% or more under recent sales is probably bait. Rewrite
   any text whose sales or dates have changed. An optional fourth item, {"target", "open", "solid"}, sets an estimate by hand
   where the sales need reading one by one (Como): check that it still holds. Keep about 20, both cities, finished and off-plan.
7. `python3 prime/prime.py tables` writes homes.csv and longer.csv. It stops with a KeyError if a pick is no longer in the data.
8. Look for new prime waterfront launches with two or three web searches, and check the ones in prime/launches.csv for changes in
   price, plan or availability. Every figure needs a page you opened. Update the file.
9. Sheet: upload the three CSVs, import each as in_homes, in_projects, in_longer (one opId each), then one applyEdits on the latest revision:
   copyCells of each imported table to A1 of its tab, deleteRows left over below it, deleteSheet of the imports, "Read me" A2, A4 and A5
   (dates and counts). Set the formats again if they are lost: prices and sizes `#,##0`, "Likely off asking" `0.0%`. Read back.
   Family estates (the user, 26 Dec 2026: a family estate on good land at a good price, in Emirates Hills, Dubai Hills, along the coast
   or in Abu Dhabi). On the Property Finder page also paste prime/pf_estates.js, `__start('estates', () => __estateRun())`, and save
   `__primeOut('estates', 0)`... as estates_1.json... (1,375 ads on 26 Dec 2026). On famproperties.com run `__fam([...])` on
   emirates-hills, dubai-hills, jumeirah-golf-estates, al-barari, the-oasis, tilal-al-ghaf, district-one-villas, district-one-west, eden-hills,
   jumeirah-bay, pearl-jumeirah and meadows, keep this year's villa and plot sales of 8,000 sq ft or more, and save them as
   land_1.json... `python3 prime/estates.py` compares them. Read every ad in prime/estate_picks.json in full with `__estateDetails([paths])`
   (save as edetails_1.json), replace those gone or no longer good value, rewrite stale text, then `python3 prime/estates.py tables` writes
   estates.csv for the "Family estates" tab, A:Y, by the same import. An ad 25% or more under like sales is probably bait or a renovation.
   Results go in /channel_private/desks/family-estates.md.
10. Update /channel_private/desks/real-estate.md: dated "For the next note" lines with links (new homes worth a call, price cuts, homes
    gone, new launches) and the refresh dates. For each new pick add its WhatsApp link, exactly as the ad's page data gives it
    (`property.contact_options`, type whatsapp; projects: `detailResult.contactOptions`). The user sends it himself: never open or send it. No separate message to the user. Commit picks.json, launches.csv and any script fix.

Developer sales are not resales. An unfinished home with fewer than two owner resales is always Rough, and its text says so.

How the estimate works, and what it misses, is in the "Read me" tab and in the comments of prime/prime.py. Change the rules on purpose,
never to make one home look better.

A home or deal that the user pastes, or a broker sends: compare it with registered sales of the same floor plan or plot size, as in
prime.py, and answer right away. For an off-plan unit with money still owed, use offplan/deal.py (last section of offplan/RUNBOOK.md).
