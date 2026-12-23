"""Turn the browser results into the tables of the "Dubai handover resale tracker" Sheet.

    python3 offplan/sheet_edits.py offplan/out slugs    # after pf.json, bayut.json and dld_list.json are saved
    python3 offplan/sheet_edits.py offplan/out tables   # after dld.json is saved too

offplan/out holds browser results as saved (see dld_match.read_saved): pf.json {"summary", "shortlist", "projects",
"agencies"} from pf_collect.js; bayut.json {"shortlist"} from bayut_collect.js, if it was read; dld_list.json and
dld.json from dld_collect.js. "slugs" prints the DLD projects to fetch. "tables" writes shortlist.csv, projects.csv,
agencies.csv and report.json. Without dld.json the sold-price columns stay blank.
"""
import csv, datetime, json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dld_match import Matcher, load_projects, read_saved

SOURCES = [("bayut.json", "Bayut"), ("pf.json", "Property Finder")]
TOP = 150
SHORT_HEAD = ["Rank", "Project", "Link", "Developer", "Handover", "Status", "Community", "Building", "Type", "Beds", "Size sqft",
              "Asking AED", "AED/sqft", "Sold AED/sqft (DLD)", "Sold price AED (DLD)", "Below sold %", "Sold price is from",
              "Latest DLD sale", "Finished median AED/sqft", "Finished comps (n)", "Discount %", "Seller wording", "Listed",
              "Agency", "Agent", "Same unit, other ads", "Agency phone", "Agency email", "Source", "Score", "Bayut ad (same unit)"]
PROJ_HEAD = ["Project", "Developer", "Handover", "Status", "Community", "Resale listings AED 1.5-8M", "With distress wording",
             "Shortlisted", "Median asking AED/sqft", "Sold AED/sqft (DLD, 12 mo)", "DLD flat sales (12 mo)",
             "Finished median AED/sqft", "Gap %", "Project page"]
AG_HEAD = ["Agency", "Shortlisted listings", "Off-plan listings AED 1.5-8M", "Top communities", "Agents on shortlisted listings",
           "Office phone", "Email", "Property Finder page"]

# --- merge sources -------------------------------------------------------------------------------------------------
# Names differ across sites ("Thyme Central Park" vs "Thyme at Central Park") and Bayut sizes come from sqm, so the
# same unit matches on name words (numbers must agree), beds, type (villa = townhouse), size within 15 sqft and price
# within 2%. Within one site, agents' copies were already folded by the browser script.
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


def merge(data):
    """Best 150 units: the 23 listing columns, then source, score and the Bayut link of a unit on both sites."""
    units = []
    for name in ("Property Finder", "Bayut"):
        for r in data.get(name, {}).get("shortlist", []):
            r = (list(r) + [None] * 24)[:24]
            hit = next((u for u in units if name not in u["links"] and same(u["row"], r)), None)
            if hit is None:
                units.append({"row": r, "links": {name: r[2]}})
                continue
            hit["links"][name] = r[2]
            if (r[23] or 0) > (hit["row"][23] or 0):
                hit["row"] = r
    units.sort(key=lambda u: (-(u["row"][23] or 0), -(u["row"][15] or 0)))
    out = []
    for i, u in enumerate(units[:TOP], 1):
        r = [i] + u["row"][1:23]
        bayut = u["links"].get("Bayut")
        src = " + ".join(n for n in ("Property Finder", "Bayut") if n in u["links"])
        out.append(r + [src, u["row"][23], bayut if bayut and bayut != r[2] else None])
    return out


# --- sold prices ---------------------------------------------------------------------------------------------------
def fmt(n):
    return f"{n:,.0f}"


def sold(row, p, today):
    """[sold AED/sqft, sold price AED, asking below sold as a share, what it is from, latest sale] for one unit."""
    if not p:
        return [None] * 5
    since = (today - datetime.timedelta(days=365)).isoformat()
    recent = [s for s in p["latest"] if s["date"] >= since and s["price"]]
    beds, ask, psf = int(row[9]), row[11], row[12]
    say = lambda what, n: f"{what}, {n} sales" + (" (rough)" if n < 10 else "")
    if kind(row[8]) == "house":
        # The register gives no bedrooms for houses, and mixes plot with built size, so whole prices are compared. An
        # odd amount (2,136,910) is the developer's contract price registered at handover, not a resale: left out.
        homes = [s for s in recent if not re.match(r"\d-bed|studio", str(s["unit"]).lower())]
        resale = [s for s in homes if s["price"] % 1000 == 0]
        last = resale[0] if resale else homes[0] if homes else None
        latest = f"{last['date']}: AED {fmt(last['price'])}" if last else None
        if len(resale) < 3:
            return [None, None, None, "too few resales" if homes else None, latest]
        alike = [s for s in resale if s["sqm"] and row[10] and abs(s["sqm"] * 10.764 / row[10] - 1) <= 0.15]
        what = f"last {len(resale)} house resales, beds unknown (rough)"
        if len(alike) >= 2:
            resale, what = alike, f"{len(alike)} house resales of similar size (rough)"
        prices = sorted(s["price"] for s in resale)
        core = prices[1:-1] if len(prices) >= 5 else prices
        if core[-1] > 1.6 * core[0]:
            return [None, None, None, "house sizes too mixed", latest]
        mid = statistics.median(prices)
        return [None, round(mid), round(1 - ask / mid, 3), what, latest]
    label = f"{beds}-bed"
    mine = [s for s in recent if str(s["unit"]).lower().startswith(label)]
    resale = [s for s in mine if s["price"] % 1000 == 0 and s["psf"]]       # odd amounts are usually the developer's own sales
    show = (resale or mine)[:1]
    latest = f"{show[0]['date']}: AED {fmt(show[0]['price'])}" if show else None
    size = next((z for z in p["sizes"] if z["size"].startswith(label) and z["psf"]), None)
    if size:
        # Ads often count terraces in the size, which flatters AED/sqft. So the smaller of the two gaps is kept: per
        # sqft, and whole price against the usual price for the same beds.
        gap = min(1 - psf / size["psf"], 1 - ask / size["price"])
        what = say(label, size["n"])
        if resale:                      # the medians mix resales with developer sales: resales have the last word
            gap = min(gap, 1 - psf / statistics.median(s["psf"] for s in resale))
        elif "rough" not in what and p["latest"][0]["sale"] == "off-plan":
            what += " (may be developer prices)"
        return [round(size["psf"]), round(size["price"]), round(gap, 3), what, latest]
    if p["psf"] and p["n"] >= 5:
        return [round(p["psf"]), None, round(1 - psf / p["psf"], 3), f"all unit sizes, {p['n']} sales (rough)", latest]
    return [None, None, None, "too few sales", latest]


def write(path, head, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows([["" if c is None else c for c in r] for r in rows])


def main(out, step):
    path = lambda f: os.path.join(out, f)
    data = {name: read_saved(path(f)) for f, name in SOURCES if os.path.exists(path(f))}
    pf = data["Property Finder"]
    start = pf["summary"].get("window", [""])[0][:7]
    for d in data.values():             # one handover window for both sites
        d["shortlist"] = [r for r in d["shortlist"] if (r[4] or "") >= start]
    short, projects = merge(data), pf.get("projects", [])
    find = Matcher(load_projects(path("dld_list.json"))).find if os.path.exists(path("dld_list.json")) else lambda *a: None
    unit_dld = [find(r[1], r[7], r[6]) for r in short]
    proj_dld = [find(r[0], "", r[4]) for r in projects]
    if step == "slugs":
        print(json.dumps(sorted({p["slug"] for p in unit_dld if p})))
        missing = sorted({f"{r[1]} | {r[7]} | {r[6]}" for r, p in zip(short, unit_dld) if not p})
        print("No DLD project matched (add to dld_names.json if one exists):", *missing, sep="\n  ", file=sys.stderr)
        return
    dld = read_saved(path("dld.json")) if os.path.exists(path("dld.json")) else {"through": None, "projects": {}}
    today = datetime.date.fromisoformat(pf["summary"]["date"])
    full = []
    for r, p in zip(short, unit_dld):
        s = sold(r, dld["projects"].get(p["slug"]) if p else None, today)
        full.append(r[:13] + s + r[13:])
    write(path("shortlist.csv"), SHORT_HEAD, full)
    write(path("projects.csv"), PROJ_HEAD, [list(r[:9]) + [p and p["med"], p and p["n"]] + list(r[9:12]) for r, p in zip(projects, proj_dld)])
    write(path("agencies.csv"), AG_HEAD, [list(r)[:8] for r in pf.get("agencies", [])])
    checked = [r for r in full if r[15] is not None]
    below = [r for r in checked if r[15] > 0]
    best = sorted(below, key=lambda r: ("(" in r[16], -r[15]))      # same beds, 10+ sales and a recent resale first
    brief = lambda r: dict(zip(["rank", "project", "link", "handover", "building", "type", "beds", "sqft", "ask", "sold_psf", "sold_price",
                                "below_sold", "from", "latest", "wording", "listed", "agency", "score"],
                               [r[0], r[1], r[2], r[4], r[7], r[8], r[9], r[10], r[11], r[13], r[14], r[15], r[16], r[17], r[21], r[22], r[23], r[29]]))
    report = {"date": str(today), "dld_through": dld["through"], "rows": {"shortlist": len(full), "projects": len(projects), "agencies": len(pf.get("agencies", []))},
              "with_sold_price": len(checked), "solid": sum("(" not in r[16] for r in checked), "below_sold": len(below), "above_sold": sum(r[15] < 0 for r in checked),
              "best": [brief(r) for r in best[:15]],
              "best_rough": [brief(r) for r in best if "(" in r[16]][:10], "links": [r[2] for r in full]}
    json.dump(report, open(path("report.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "links"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
