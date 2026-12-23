"""Check one off-plan deal a broker sends against real sales in the same project.

    python3 offplan/deal.py offplan/out/deal.json --beds 2 --sqft 878 --price 2000000 [--op 1850000 --paid 40] [--house]

deal.json is the project's record, saved from __ddDeal('<slug>') in handover_collect.js. --price is the full price asked
(what the seller wants plus what is still owed), --op the original price and --paid the % of it paid to the developer.
"""
import argparse, datetime, json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dld_match import read_saved


def check(p, beds, sqft, price, op=None, paid=None, house=False, today=None):
    today = today or datetime.date.today()
    since = (today - datetime.timedelta(days=365)).isoformat()
    kind = re.compile("villa|townhouse|house", re.I) if house else re.compile(rf"^{beds} B/R", re.I)
    alike = [s for s in p.get("recent_sales") or [] if s["date"] >= since and kind.search(s["property"]) and s["price_aed"]]
    resales = [s for s in alike if s["price_aed"] % 1000 == 0]          # odd amounts are usually the developer's own sales
    if house:
        resales = [s for s in resales if s.get("sqft") and abs(s["sqft"] / sqft - 1) <= 0.15]
    year = next((b for b in p.get("bedrooms") or [] if b["label"].startswith(f"{beds}-bed") and b["price_median"]), None)
    gaps = {}
    if year and not house:
        gaps[f"12-month median price, {year['n']} sales"] = (year["price_median"], 1 - price / year["price_median"])
        if year["psf_median"]:
            gaps["12-month median per sqft"] = (year["psf_median"] * sqft, 1 - price / sqft / year["psf_median"])
    if len(resales) >= 3:
        gaps[f"median price of the last {len(resales)} resales"] = ((m := statistics.median(s["price_aed"] for s in resales)), 1 - price / m)
        if not house:
            psf = statistics.median(s["psf"] for s in resales)
            gaps[f"per sqft of the last {len(resales)} resales"] = (psf * sqft, 1 - price / sqft / psf)
    out = {"project": p["entity"], "sales through": p["through"], "asking": price, "per sqft": round(price / sqft),
           "against": {k: {"value": round(v), "asking below it %": round(g * 100, 1)} for k, (v, g) in gaps.items()},
           "below real sales % (most cautious)": round(min(g for _, g in gaps.values()) * 100, 1) if gaps else None,
           "solid": bool(resales) and ((year["n"] if year and not house else len(resales)) >= 10),
           "latest same-size sales": [f"{s['date']}: AED {s['price_aed']:,.0f}, {s['sqft']:,.0f} sqft, {s['registration']}" for s in (resales or alike)[:5]]}
    seen = [(i["date"], i["completion_pct"]) for i in (p.get("construction") or {}).get("inspections") or []]
    out["site inspections"] = [f"{d}: {c}%" for d, c in seen[-3:]]
    if op and paid is not None:
        owed = op * (1 - paid / 100)
        out["money"] = {"still owed to the developer": round(owed), "to the seller now": round(price - owed),
                        "seller's gain or loss on the original price": round(price - op), "4% registration fee on the price": round(price * 0.04)}
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("file")
    for name, kind in (("beds", int), ("sqft", float), ("price", float)):
        a.add_argument("--" + name, type=kind, required=True)
    a.add_argument("--op", type=float)
    a.add_argument("--paid", type=float)
    a.add_argument("--house", action="store_true")
    a = a.parse_args()
    print(json.dumps(check(read_saved(a.file), a.beds, a.sqft, a.price, a.op, a.paid, a.house), indent=1))
