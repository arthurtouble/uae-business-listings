# Family estates in Dubai and Abu Dhabi: daily check

Run by a scheduled task through the built-in browser pane of the Claude desktop app on the user's Mac. No one is watching: ask
nothing, never sign in, never try to get past a human check, captcha or block, save nothing on the Mac, never contact an agent,
seller or developer, never open a WhatsApp link, and keep no seller details.

Brief (the user, 27 Dec 2026, replaces the wider lists): only family estate style homes in prime places, off-plan or ready: Emirates
Hills, Dubai Hills, the beachfront, Palm Jebel Ali, and in Abu Dhabi for example Saadiyat. Tell him when a new one appears. Keep that
list updated, and new off-plan projects. High signal: a short list of good ones. Up to about $20M (AED 75M) each. Nothing distressed.
Places and size rules are at the top of prime/estates.py.

The list goes to two places:
- /mnt/project-files/property/estates.json, written by `estates.py tables`. The home page reads it at 08:19 and 17:49 Dubai, marks a
  home New from its first_seen date, and tells the user. Ids never change: the number in the ad link.
- Sheet https://claude.ai/artifact/VZ6BPRq1jRb4vSURqV8C8z (slug e73adff5-9fed-4e43-9098-06dad2aaedb3, workbook node 9ce61e9a-4b6d): "Family
  estates" A:Y, "New projects" A:O, "Read me" A2 and A4. Tabs named "Old ..." are hidden and no longer updated.

The browser tool answers within 45 seconds: `__start` long work, then ask `await __wait(name)`. A result over about 60 KB is saved to a
file that the answer names: copy it into prime/out/, never retype it. Set AS_OF=<today> for every script.
Sales files (land_*, fam_*, adrec_*) must be in prime/out/. If they are missing, do "Mondays" step 1 first.

## Every day (about 5 minutes)

1. Open https://www.propertyfinder.ae/en/search?c=1&l=1, paste prime/pf_estates.js, `__start('estates', () => __estateRun())` (about 85
   seconds, 1,402 ads on 27 Dec 2026). Replace out/estates_1.json... with `__primeOut('estates', 0)` and on. If pages went unread or
   there are under 1,000 ads, stop: a partial scan would call old homes new later.
2. `python3 estates.py` compares every estate with registered sales. `python3 estates.py new` prints homes not seen before and price cuts
   of 5% or more, and records them in seen_estates.json. Run `new` once only, after the scan is good.
3. Read each new home's ad in full with `__estateDetails([paths])`, together with every ad in estate_picks.json, and save it as
   edetails_1.json. Add a new home to estate_picks.json only if the plot, place and price hold up: it asks no more than about 10% over
   like sales, or it is rare enough to say why. Asking 25% or more under them is probably bait, unless it needs building work.
   The last item is the date first seen: today for a new home. A home reposted under a new number keeps its old id and date: if the
   old ad is gone, change the id and keep the date.
   "why" and "check" are one or two short sentences each, in plain words (the user, 27 Dec 2026: far less text).
   Then run `python3 estates.py tables` and `python3 estates.py same`: sales of the same plot size often show what that very home
   sold for. On 29 Dec 2026 this removed a Bashayer villa asking 18.5M: four of the same plot and house size sold for 9.9M to 11.0M since May.
   Every home and launch needs a post in posts.json (the user, 29 Dec 2026: like a post on X, understood without clicking). 40 to 100
   words, two short paragraphs with a blank line between: what and where, how it compares with real sales, what to ask first. Never
   our likely price. Rewrite it when the price or a fact changes.
   Each also needs a summary in summaries.json (the user, 29 Dec 2026, 14:45): one or two sentences, 200 characters at most, with what
   decides it (size, how far built, the ask against past sales). It shows on the closed post under the title, so it does not repeat the
   title. A tap swaps it for the post, so the post must read on its own. Rewrite both when the price or a fact changes.
4. Take out picks whose ad is gone (missing from the scan, or `is_available` false: a withdrawn ad's page still opens), rewrite text that is no longer true, and keep the list best first. No fixed count.
   Since 29 Dec 2026 (14:57) every home and launch in the file appears in the user's For You feed at its first_seen date, new ones on
   top. A changed ask, a home that becomes Ready, and a launch's new starting price or on_sale value bring the post back to the top. So
   add a home or launch as soon as it passes the checks, with its post and summary, and rewrite both when a price or status changes.
   first_seen is the date in seen_estates.json. Never pad with weak ones.
5. `python3 estates.py tables`. Read estates.json back after ten seconds. If anything changed besides the date, import out/estates.csv into
   the sheet: upload it, import it as in_estates, copyCells to "Family estates" A1, deleteRows left below it, deleteSheet of the import,
   and update "Read me" A2 and A4. Prices and sizes show as `#,##0`, "Likely off asking" as `0.0%`.
6. Commit estate_picks.json, posts.json, summaries.json and seen_estates.json. Update /channel_private/desks/family-estates.md only if the list changed.
7. The user's marks on homes are in the home page's database (artifact c99d2250-7daa-4580-93ac-39477599ab25, collection marks, ids
   home-<ad number>). Drop a home he skipped or marked "Not for me", add it to rejected.json with its other ads (a repost under a new number counts too), never add it back, and learn from the pattern. For one he
   likes, do a deeper check: is it still for sale, recent sales, building progress, and what to ask the agent. Contact nobody.
   Do this for every new Dubai home before writing it up (all 16 older ones were checked on 31 Dec 2026). To find what a home itself last sold for: `/en/transactions/buy/dubai/<sector slug>?period=5y&page=N` on propertyfinder.ae lists plot,
   house size, beds and price of each registered sale (`__NEXT_DATA__`, `list.transactionList`; use `rent` for leases). Same plot, house and beds
   as the ad is the same home; a similar plot with another house size is not. Read the ad's photos too: they show roads, condition and
   computer-made rooms that the text leaves out.

## Mondays, after the daily check

1. Sales: on https://famproperties.com/transactions/sale paste fam_collect.js, `__start('fam', () => __fam())` and save `__famOut(0)`,
   `__famOut(1500)`... as fam_1.json... Then `__fam([...])` on emirates-hills, dubai-hills, jumeirah-bay, pearl-jumeirah and world-islands,
   keep villa and plot sales of 7,000 sq ft or more, and save them as land_1.json... On https://adrec.gov.ae/en/market-data paste
   adrec_collect.js, `__start('ad', () => __adrec(<18 months ago>, <today>))` and save `__adOut(0)`, `__adOut(1800)`... as adrec_1.json...
2. Building progress: on https://datadubai.ae read `/projects/<slug>.json` (`construction.inspections`) for the projects in built.csv.
   Abu Dhabi: search for ADREC's progress reports. Update the text of unfinished picks.
3. Launches: two or three web searches for new villa projects in the prime places, and check those in launches.csv for changes in price,
   plan or availability. Every figure needs a page you opened. Villas and plots first. First seen is the date we found it. Copy the
   file to the "New projects" tab the same way.
4. Run steps 2 to 6 of the daily check again on the new sales, without `new`.
5. Update /channel_private/desks/real-estate.md (method and dates).

An ad that says finished may not be. UNBUILT in estates.py lists places where nothing has been handed over: check it once a month.
A launch that sold out keeps showing developer sales in the register for months, so check what is left before telling the user to ask.
Developer sales are not resales. An unfinished home with fewer than two owner resales is always Rough, and its text says so.
A home may be set by hand in estate_picks.json ({"target", "open", "solid"}): check each week that it still holds.
Change the rules on purpose, never to make one home look better.

A home or deal that the user pastes, or a broker sends: compare it with registered sales of the same floor plan or plot size, as in
prime.py, and answer right away. For an off-plan unit with money still owed, use offplan/deal.py (last section of offplan/RUNBOOK.md).
pf_prime.js, picks.json and `prime.py tables` made the wider lists that stopped on 24 December 2026.
