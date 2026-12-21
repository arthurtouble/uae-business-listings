"""Turn the browser results into Sheet edits for the "Dubai handover resale tracker".

    python3 offplan/sheet_edits.py offplan/out <RUN_DATE> <shortlist_last_row> <projects_last_row> <agencies_last_row>

Reads offplan/out/pf.json (from pf_collect.js) and, if present, bayut.json and dubizzle.json in the same shape:
{"shortlist": [[A..W, score(, source)], ...], "projects": [[A..L], ...], "agencies": [[A..H], ...]}.
The *_last_row arguments are the current last filled row of each tab (from readSheets filledRange), so that rows
left over from last week are cleared. Writes offplan/out/edits.json: the "edits" list for one applyEdits call.
"""
import json, os, sys

out_dir, run_date = sys.argv[1], sys.argv[2]
last = {"Shortlist (top 150)": int(sys.argv[3]), "Projects handing over": int(sys.argv[4]), "Agencies": int(sys.argv[5])}
SOURCES = [("pf.json", "Property Finder"), ("bayut.json", "Bayut"), ("dubizzle.json", "Dubizzle")]
SOURCES_NAMES = [(n, f) for f, n in SOURCES]
TOP = 150

data = {}
for f, name in SOURCES:
    p = os.path.join(out_dir, f)
    if os.path.exists(p):
        data[name] = json.load(open(p))

# Shortlist: merge sources. Names differ across sites ("Thyme Central Park" vs "Thyme at Central Park") and Bayut sizes
# come from sqm, so the same unit matches on name-token overlap (numbers must agree), beds, type (villa = townhouse),
# size within 15 sqft and price within 2%. Within one site, agents' copies were already folded by the browser script.
import re
STOP = {"the", "at", "by", "tower", "building", "phase", "residences", "residence", "dubai"}
def toks(r):
    t = set(re.findall(r"[a-z0-9]+", (str(r[1]) + " " + str(r[7])).lower())) - STOP
    return {w for w in t if not w.isdigit()}, {w for w in t if w.isdigit()}
def kind(t):
    t = str(t).lower()
    return "house" if t in ("villa", "townhouse") else t
def same(a, b):
    (wa, na), (wb, nb) = toks(a), toks(b)
    if not (wa & wb) or (na and nb and not (na & nb)):
        return False
    if a[9] != b[9] or kind(a[8]) != kind(b[8]):
        return False
    if not a[10] or not b[10] or abs(a[10] - b[10]) > 15:
        return False
    return bool(a[11] and b[11]) and abs(a[11] - b[11]) <= 0.02 * max(a[11], b[11])

units = []
for name, d in data.items():
    for r in d.get("shortlist", []):
        r = list(r)[:24] + [None] * max(0, 24 - len(r))
        hit = next((u for u in units if name not in u["links"] and same(u["row"], r)), None)
        if hit is None:
            units.append({"row": r, "links": {name: r[2]}})
            continue
        hit["links"][name] = r[2]
        if (r[23] or 0) > (hit["row"][23] or 0):
            hit["row"] = r
ranked = sorted(units, key=lambda u: (-(u["row"][23] or 0), -(u["row"][15] or 0)))[:TOP]
short = []
for i, u in enumerate(ranked, 1):
    r = u["row"][:23]
    r[0] = i
    src = " + ".join(n for n, _ in SOURCES_NAMES if n in u["links"])
    other = u["links"].get("Bayut") if r[2] != u["links"].get("Bayut") else None
    short.append(r + [src, u["row"][23], other])     # X Source, Y Score, Z Bayut link for a unit also on Bayut

def merged(tab):
    rows = []
    for d in data.values():
        rows += d.get(tab, [])
    return rows

projects = sorted(merged("projects"), key=lambda r: (-(r[7] or 0), -(r[5] or 0)))
agencies = {}
for r in merged("agencies"):          # same agency on several sites: add the counts
    a = agencies.get(r[0])
    if a is None:
        agencies[r[0]] = list(r)
    else:
        a[1] = (a[1] or 0) + (r[1] or 0); a[2] = (a[2] or 0) + (r[2] or 0)
agencies = sorted(agencies.values(), key=lambda r: (-(r[1] or 0), -(r[2] or 0)))[:60]

def block(sheet, rows, width):
    """writeCells from A2, padded with blank rows down to last week's last row so leftovers are cleared."""
    rows = [list(r)[:width] + [None] * (width - len(r[:width])) for r in rows]
    pad = max(0, last[sheet] - 1 - len(rows))
    rows += [[None] * width] * pad
    return {"kind": "writeCells", "sheet": sheet, "topLeft": "A2", "rows": rows} if rows else None

edits = [e for e in [
    block("Shortlist (top 150)", short, 26),
    block("Projects handing over", projects, 12),
    block("Agencies", agencies, 8),
] if e]
json.dump(edits, open(os.path.join(out_dir, "edits.json"), "w"))
print(json.dumps({"shortlist": len(short), "projects": len(projects), "agencies": len(agencies),
                  "sources": {k: len(v.get("shortlist", [])) for k, v in data.items()},
                  "links": [r[2] for r in short]}))
