"""Fold what the desktop app's browser saw (browser/inbox/<site>.json) into the data files.

Each inbox file: {"site": ..., "new": [rows], "removed": [urls], "price": [[url, price]], "details": [{u, ...}]}
as returned by __collect() plus __details() in browser/collect.js.
Usage: python browser_merge.py DATA_DIR INBOX_DIR RUN_DATE
"""
import json, sys
from pathlib import Path

DATA, INBOX, RUN_DATE = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
def load(n): p = DATA / n; return json.loads(p.read_text()) if p.exists() else []
def save(n, o): (DATA / n).write_text(json.dumps(o, ensure_ascii=False))

FILES = {'bfs_com': ('bfs_scrape_1_businessesforsale.json', 'bfs_detail_businessesforsale_com.json'),
         'dubizzle': ('bfs_scrape_2_dubizzle.json', 'bfs_detail_dubizzle.json'),
         'aceelites': ('bfs_scrape_6_aceelites_v2.json', 'bfs_detail_aceelites.json'),
         'bxb': ('bfs_scrape_3_bxb.json', 'bfs_detail_bxb_pages.json')}
refreshed = json.loads((DATA / 'refreshed.json').read_text()) if (DATA / 'refreshed.json').exists() else {}
report = []
for site, (scrape_f, detail_f) in FILES.items():
    p = INBOX / f'{site}.json'
    if not p.exists(): report.append(f'{site}: no browser data this run'); continue
    box = json.loads(p.read_text())
    if box.get('error'): report.append(f"{site}: browser said {box['error']}"); continue
    rows, details = load(scrape_f), load(detail_f)
    gone = set(box.get('removed', []))
    prices = dict(box.get('price', []))
    have = {r['u'] for r in rows}
    rows = [r for r in rows if r['u'] not in gone]
    for r in rows:
        if r['u'] in prices:
            if site == 'bfs_com': r.setdefault('f', {})['Asking Price'] = prices[r['u']]
            r['price'] = prices[r['u']]
    det = {d['u']: d for d in details}
    for d in box.get('details', []): det[d['u']] = d
    if site == 'bxb':   # bxb rows are built from the listing pages
        for d in box.get('details', []):
            if d['u'] not in have:
                rows.append({'t': d.get('title') or d['u'].rstrip('/').split('/')[-1], 'price': d.get('asking price', ''), 'u': d['u'], 'tags': ''})
        enrich = {e['u']: e for e in load('bfs_enrich_bxb.json')}
        for d in box.get('details', []): enrich[d['u']] = d
        save('bfs_enrich_bxb.json', [e for u, e in enrich.items() if u not in gone])
    else:
        for r in box.get('new', []):
            if r['u'] not in have: rows.append(r)
    save(scrape_f, rows)
    save(detail_f, [d for u, d in det.items() if u not in gone])
    refreshed[scrape_f] = RUN_DATE
    report.append(f"{site}: {box.get('total')} listings seen, {len(box.get('new', []))} new, {len(gone)} removed, "
                  f"{len(prices)} price changes, {len(box.get('details', []))} listing pages read")
(DATA / 'refreshed.json').write_text(json.dumps(refreshed, indent=1))
print('\n'.join(report))
