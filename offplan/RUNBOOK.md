# Weekly refresh: Dubai handover resale tracker (off-plan resales near handover)

Run by a scheduled task bound to the user's Mac (Claude desktop app open, built-in browser pane). No one is watching:
never ask questions, never sign in anywhere, never try to get past a human check, captcha or block, never download.

Sheet: https://claude.ai/artifact/VZ6BPRq1jRb4vSURqV8C8z (slug e73adff5-9fed-4e43-9098-06dad2aaedb3), workbook node
9ce61e9a-4b6d, engine "workbook" (Claude Docs connector; read `guide` topic.sheets first). Tabs written here:
"Shortlist (top 150)" A:Z (X Source, Y Score, Z Bayut link), "Projects handing over" A:L, "Agencies" A:H, and "Read me" A2. Leave "Desks & mortgage brokers" alone.

Criteria (from the user, Dec 2026): 2-4 bed apartments, townhouses and villas, AED 1.5-8M, in Dubai projects handed over
in the last 6 months or due by Sep 2027. Kept if the ad shows seller pressure (below OP, urgent, motivated, distress,
below market, must sell) or its AED/sqft is 15%+ under the median asking AED/sqft of finished listings with the same
community, type and beds (5+ comparables). Score: wording +2, discount up to +4 (full at 40%), top developer +1.5,
handover by Jun 2027 +1. Same unit from several agents or sites shows once.

1. Load the built-in browser tools (ToolSearch "mcp__remote-devices__Claude_Browser__", max 30). If they cannot reach
   the Mac (app closed, asleep), stop quietly: the next run tries again.
2. Open https://www.propertyfinder.ae/en/search?c=1&l=1 in a tab (preview_start). If it shows a human check, error or
   sign-in, stop and report it; do not try to get past it.
3. javascript_tool: the whole of offplan/pf_collect.js, then `__start('pf', () => __pfRun())`, then `await __wait('pf')`
   repeated until it returns the summary (about 30-40 minutes). If the summary has "error", stop and report it.
4. Read the result in parts: `__pfPart('shortlist', 0, 50)`, `(…, 50, 50)`, `(…, 100, 50)`, `__pfPart('projects', 0, 100)`,
   `__pfPart('agencies', 0, 60)`, and save them with the Write tool as offplan/out/pf.json:
   {"summary": …, "shortlist": [...], "projects": [...], "agencies": [...]} (copy the values exactly; no retyping by hand).
5. Bayut: if offplan/bayut_collect.js exists, open a https://www.bayut.com/ tab first (its first load may show a 503 bot
   check that clears by itself after a few seconds; if it does not clear, skip Bayut), paste the file, run
   `__start('bayut', () => __bayutRun())`, `await __wait('bayut')` until done (15-20 minutes), read
   `__bayutPart('shortlist', from, n)`, `('projects', …)`, `('agencies', …)` the same way, and save offplan/out/bayut.json.
   Dubizzle has no script on purpose (most of its off-plan ads are the same Bayut ads, and bulk reads hit a captcha).
   A site that fails is skipped and named in the report.
6. Sheet: `readSheets` for each tab's filledRange (its last row) and `readCells` "Shortlist (top 150)" C2:C<last row> (last
   week's links, for the report). Then
   `python3 offplan/sheet_edits.py offplan/out <RUN_DATE> <shortlist last row> <projects last row> <agencies last row>`
   and send offplan/out/edits.json as the "edits" of one applyEdits (base = the revision just read), adding:
   - writeCells "Read me" A2: "Source: Property Finder[, Bayut, Dubizzle] resale listings in Dubai projects handed over
     since <window start> or due by Sep 2027 (<listings> listings, <projects> projects), refreshed <RUN_DATE>."
   If the update is refused for its base, read again and resend once. Read A1:Z3 of the Shortlist to check it landed.
7. Report in a few lines: listings read, projects, how many in the top 150 are new since last week (links not in last
   week's C column) with the 3 best of them (project, beds, asking AED, discount, link), how many dropped out, and any
   site not read. Discounts compare with asking prices, not sales: say to check DXB Interact before any offer.

Rules: never contact an agent or seller, never store seller names, phones or emails (agency office contacts and agent
names shown publicly on the listing are fine, as before). offplan/out/ is not committed.
