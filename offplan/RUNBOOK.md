# Weekly refresh: Dubai handover resale tracker (off-plan resales near handover)

**Retired on 24 December 2026**: the weekly refresh now follows prime/RUNBOOK.md. Only the last section, "A deal pasted by the user",
is still in use.

Run by a scheduled task in the STE Scout project, on the user's Mac (Claude desktop app open, built-in browser pane).
No one is watching: never ask questions, never sign in anywhere, never try to get past a human check, captcha or block,
never save anything on the Mac.

Sheet: https://claude.ai/artifact/VZ6BPRq1jRb4vSURqV8C8z (slug e73adff5-9fed-4e43-9098-06dad2aaedb3), workbook node
9ce61e9a-4b6d, engine "workbook" (Claude Docs connector; read `guide` topic.sheets and topic.sheets-import first). Tabs
written here: "Shortlist (top 150)" A:AE, "Final payments due" A:AA, "Projects handing over" A:N, "Agencies" A:H, and "Read me" A2 and A18. Leave
"Desks & mortgage brokers" and the rest of "Read me" alone.

Criteria (from the user, Dec 2026): 2-4 bed apartments, townhouses and villas, AED 1.5-8M, in Dubai projects handed over
in the last 6 months or due by Sep 2027. Kept if the ad shows seller pressure (below OP, urgent, motivated, distress,
below market, must sell) or its AED/sqft is 15%+ under the median asking AED/sqft of finished listings with the same
community, type and beds (5+ comparables). Score: wording +2, discount up to +4 (full at 40%), top developer +1.5,
handover by Jun 2027 +1. Same unit from several agents or sites shows once. The score does not use sold prices.

Sold prices (columns N:R): the Dubai Land Department (DLD) sales register, by project, from the free files of
dubairealestatedata.com (CC BY 4.0; credit it). DLD's own search page has a captcha: leave it alone. Flats compare with
sales of the same beds in the same project over 12 months, keeping the smaller of the gap per sqft and the gap on the whole
price, because ads often count terraces in the size. Off-plan medians mix resales with the developer's own sales (odd amounts
such as 2,923,764), so recent resales of the same beds cap the gap, and "may be developer prices" says none was found. Houses
compare whole prices with the project's last resales, of similar size where there are two, beds unknown, so they are always
marked rough, and left blank where sizes are too mixed. "rough" also means fewer than 10 sales or all unit sizes mixed.

The browser tool answers within 45 seconds: start long work with `__start`, then ask `await __wait(name)` again.
A result over about 60 KB is saved to a file by the harness, and the answer names the file: copy that file, never retype it.
A smaller result comes back as text: ask for it padded, as `({value: X, pad: 'x'.repeat(200000)})`, so it is saved too.

1. Load the built-in browser tools (ToolSearch "mcp__remote-devices__Claude_Browser__", max 30). If they cannot reach
   the Mac (app closed, asleep), stop quietly: the next run tries again.
2. Property Finder: open https://www.propertyfinder.ae/en/search?c=1&l=1 in a tab (preview_start). If it shows a human
   check, error or sign-in, stop and report it. javascript_tool: the whole of offplan/pf_collect.js, then
   `__start('pf', () => __pfRun())`. It takes 40-60 minutes; `__pfProg` says how far it is. While it runs do step 3, then
   end the turn with send_later (20 minutes) instead of waiting in a loop.
3. Bayut, at the same time in a second tab: open https://www.bayut.com/for-sale/property/dubai/ (its first load may show a
   503 bot check that clears by itself after a few seconds; if it does not clear, skip Bayut), paste
   offplan/bayut_collect.js, `__start('bayut', () => __bayutRun())` (15-25 minutes). Dubizzle has no script on purpose
   (most of its ads are the same Bayut ads, and bulk reads hit a captcha). A site that fails is skipped and named.
4. When both are done, check `await __wait('pf')` has no "error" and few unread projects, then save to offplan/out/:
   pf.json from `window.__pf` (summary, shortlist, projects, agencies); bayut.json from
   `({shortlist: window.__bayutRows.slice(0, 400)})`.
5. Sold prices: open https://www.dubairealestatedata.com/projects in a tab, paste offplan/dld_collect.js, save
   `await __dldList()` as offplan/out/dld_list.json. `python3 offplan/sheet_edits.py offplan/out slugs` prints the projects
   to fetch: `__start('dld', () => __dldSales([...]))`, `await __wait('dld')`, saved as offplan/out/dld.json. It also lists
   units with no DLD project: if the list plainly holds the same project under another name, add it to
   offplan/dld_names.json (and push that); if not, leave it blank. A wrong match is worse than a blank.
6. `python3 offplan/sheet_edits.py offplan/out tables` writes shortlist.csv, projects.csv, agencies.csv and report.json.
   Look over a few rows of report.json before writing.
7. Sheet: `readSheets` and `readCells` "Shortlist (top 150)" C2:C<last row> (last week's links, for the report). Upload the
   three CSVs as assets of the Sheet and import each with importFile (sheetName "in_shortlist", "in_projects",
   "in_agencies"; one opId each). Then one applyEdits on the latest revision, for each tab: deleteRows of any rows below
   the new last row, copyCells of the whole imported table to A1, deleteSheet of the import; formatCells bold on row 1;
   the number formats of step 8; writeCells "Read me" A2: "Source: Property Finder[ and Bayut] resale listings in Dubai
   projects handed over since <window start> or due by Sep 2027 (<listings> Property Finder listings, <projects>
   projects), refreshed <RUN_DATE>. Sold prices: Dubai Land Department register to <dld_through>, via
   dubairealestatedata.com."
   If the update is refused for its base, read again and resend once. Read A1:R4 to check it landed, and `list_assets` to
   check no upload is left.
8. Number formats: Shortlist K:O and S:T `#,##0`, P and U `0%`; Projects I:L `#,##0`, M `0%`.
8b. Final payments due (projects where buyers owe 40% or more at or after handover), after the steps above, so that a failure
   here never costs the main refresh:
   a. Property Finder tab: paste offplan/handover_collect.js, `__start('plans', () => __hoPlans())` (about 15 minutes), save
      `__hoOut('list')` as offplan/out/plans.json. Delete old dd_*.json and ads_*.json first.
   b. `python3 offplan/handover.py offplan/out slugs`; on any https://datadubai.ae project page paste the same script,
      `__start('dd', () => __ddRecord([...]))`, save in parts as dd_1.json, dd_2.json.
   c. `python3 offplan/handover.py offplan/out pick`; in the Property Finder tab `__start('ads', () => __hoAds([...]))`, save in
      parts as ads_1.json, ads_2.json… (each part under 250 KB of rows).
   d. `python3 offplan/handover.py offplan/out table`. Portals sometimes swap "during construction" and "at handover". For a
      new project in the top 15, or with over 60% at handover, check the plan with two web searches and add it to
      offplan/handover_plans.json (and push that), then run this again.
   e. Import handover.csv as "in_payments", then as in step 7: copyCells to A1 of "Final payments due", delete rows left over,
      delete the import. Formats: J:K and Q `0%`, M:P and U `#,##0`. "Read me" A18: the counts and date.
9. Update /channel_private/desks/real-estate.md in project memory: the dated "For the next note" lines at the top (what is new
   and the best 3 units checked against sold prices, and what changed in the final payments tab), the current best units, what changed, and the refresh dates.
10. Report in the "For the next note" lines of that file, dated and with links, not as a message (the user reads one document
   twice a day, written from it): listings read, projects, how many in the top 150 are new since last week (links not in last
   week's C column) with the 3 best that also sit below sold prices (project, beds, asking AED, gap to sold, sales behind
   it, link), how many dropped out, how many ask more than recent sales, and any site not read.

Rules: never contact an agent or seller, never store seller names, phones or emails (agency office contacts and agent
names shown publicly on the listing are fine, as before). offplan/out/ is not committed.

## A deal pasted by the user

Find the project's slug in dld_list.json or on datadubai.ae, save `await __ddDeal('<slug>')` as
offplan/out/deal.json, then `python3 offplan/deal.py offplan/out/deal.json --beds 2 --sqft 900 --price 2000000 --op 1900000
--paid 40`. Say how solid it is, what is owed at handover, and what is missing (unit's own sales, Oqood, NOC).
