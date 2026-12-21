"""Turn the browser results into Sheet edits for the "Dubai handover resale tracker".

    python3 offplan/sheet_edits.py offplan/out <RUN_DATE> <shortlist_last_row> <projects_last_row> <agencies_last_row>

Reads offplan/out/pf.json (from pf_collect.js) and, if present, bayut.json and dubizzle.json in the same shape:
{"shortlist": [[A..W, score], ...], "projects": [[A..L], ...], "agencies": [[A..H], ...]}.
The *_last_row arguments are the current last filled row of each tab (from readSheets filledRange), so that rows
left over from last week are cleared. Writes offplan/out/edits.json: the "edits" list for one applyEdits call.
"""
import json, os, sys

out_dir, run_date = sys.argv[1], sys.argv[2]
last = {"Shortlist (top 150)": int(sys.argv[3]), "Projects handing over": int(sys.argv[4]), "Agencies": int(sys.argv[5])}
SOURCES = [("pf.json", "Property Finder"), ("bayut.json", "Bayut"), ("dubizzle.json", "Dubizzle")]
TOP = 150

data = {}
for f, name in SOURCES:
    p = os.path.join(out_dir, f)
    if os.path.exists(p):
        data[name] = json.load(open(p))

# Shortlist: merge sources, same unit (project + beds + type + size within ~10 sqft) shows once, best score first.
units = {}
for name, d in data.items():
    for r in d.get("shortlist", []):
        r = list(r) + [None] * (24 - len(r))
        key = (str(r[1]).strip().lower(), r[9], str(r[8]).lower(), round((r[10] or 0) / 10))
        u = units.get(key)
        if u is None:
            units[key] = {"row": r, "sources": [name]}
        else:
            if name not in u["sources"]:
                u["sources"].append(name)
            if (r[23] or 0) > (u["row"][23] or 0) or ((r[23] or 0) == (u["row"][23] or 0) and (r[11] or 9e9) < (u["row"][11] or 9e9)):
                u["row"] = r
ranked = sorted(units.values(), key=lambda u: (-(u["row"][23] or 0), -(u["row"][15] or 0)))[:TOP]
short = []
for i, u in enumerate(ranked, 1):
    r = u["row"][:23]
    r[0] = i
    src = " + ".join("PF" if s == "Property Finder" else s for s in u["sources"]) if len(u["sources"]) > 1 else u["sources"][0]
    short.append(r + [src])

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
    block("Shortlist (top 150)", short, 24),
    block("Projects handing over", projects, 12),
    block("Agencies", agencies, 8),
] if e]
json.dump(edits, open(os.path.join(out_dir, "edits.json"), "w"))
print(json.dumps({"shortlist": len(short), "projects": len(projects), "agencies": len(agencies),
                  "sources": {k: len(v.get("shortlist", [])) for k, v in data.items()},
                  "links": [r[2] for r in short]}))
