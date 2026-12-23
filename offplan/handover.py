"""Which projects have large payments falling due at or after handover, and who is selling there.

    python3 offplan/handover.py offplan/out slugs   # DLD projects to fetch, after plans.json and dld_list.json are saved
    python3 offplan/handover.py offplan/out pick    # Property Finder location ids of the ranked projects, to read their ads
    python3 offplan/handover.py offplan/out table   # after ads_*.json are saved: handover.csv

offplan/out holds, as saved from handover_collect.js: plans.json (projects and payment plans), dd_*.json (site
inspections, homes and sales on record, from datadubai.ae) and ads_*.json (resale ads). Portals' handover dates are
often wrong, so the finish date comes from the pace of the official site inspections. Every total is an estimate: the
plan is the developer's published one (portals sometimes swap the stages, so handover_plans.json holds the plans checked
by hand and wins: {"<project>": [% at handover, % after, note]}), homes sold are capped at the homes that exist, and what buyers paid is a median.
"""
import csv, datetime, glob, json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dld_match import Matcher, load_projects, read_saved

FROM_MONTHS, FINISH_BY = 4, "2027-09-30"    # finished in the last 4 months, or likely finished by this date
MIN_SHARE, MIN_SOLD, TOP = 40, 30, 40       # % of the price owed at or after handover; homes sold; projects kept
PRICE = (1_500_000, 8_000_000)              # Al's price range: at least one 2-4 bed size must sell inside it
HOMES = re.compile(r"^(2|3|4)-bed|villa|townhouse", re.I)
KNOWN = re.compile(r"emaar|meraas|nakheel|dubai properties|sobha|aldar|ellington|omniyat|select group|wasl|damac|binghatti|danube|azizi|"
                   r"samana|imtiaz|nshama|deyaar|\bmag\b|arada|majid|meydan|tiger|reportage|vincitore|object|beyond|h&h|dubai south|habtoor", re.I)


def lines(path):
    return [json.loads(x) for x in read_saved(path).split("\n")]


def match(m, title, place):
    """The DLD project for a Property Finder project, phase numbers included, or None."""
    parts = (place or "").split(",")
    names = [title] + (parts[-1:] if len(parts) > 2 else [])
    for t in names:
        if t in m.fixed:
            return m.by_name.get(str(m.fixed[t]).lower()) if m.fixed[t] else None
    for t in names:
        p = m.one(t, f"{title} {place}")
        if p:
            return p
    return None


def owed(plan):
    """(% due at handover, % due after it) of one published plan, or None when it does not add up to 100."""
    by = {label: value for label, value in plan}
    if sum(v or 0 for v in by.values()) != 100:
        return None
    return by.get("handover", 0) or 0, by.get("after_handover", 0) or 0


def finish(status, seen, today):
    """(finished?, date, basis) from site inspections [[date, % built]], or None when they do not say."""
    seen = [(datetime.date.fromisoformat(d), p) for d, p in seen if p is not None]
    full = next((d for d, p in seen if p >= 99.9), None)
    if full:
        return True, full, f"100% built on {full}"
    if status == "Finished" or not seen:
        return None                                     # finished on paper with no date: too old or too vague to use
    last, pct = seen[-1]
    if (today - last).days > 300:
        return None                                     # a site nobody has inspected for ten months is stalled or unknown
    back = [x for x in seen[:-1] if 90 <= (last - x[0]).days <= 400]
    if not back:
        return None
    pace = (pct - back[0][1]) / ((last - back[0][0]).days / 30.4)
    if pace <= 0.2:
        return None
    due = max(today, last + datetime.timedelta(days=30.4 * (100 - pct) / pace))
    return False, due, f"{pct:.0f}% built on {last}, {pace:.1f} points a month"


def ranked(out):
    today = datetime.date.today()
    start = today - datetime.timedelta(days=round(30.4 * FROM_MONTHS))
    end = datetime.date.fromisoformat(FINISH_BY)
    m = Matcher(load_projects(f"{out}/dld_list.json"))
    dd = {d[0]: d for f in sorted(glob.glob(f"{out}/dd_*.json")) for d in lines(f)}
    checked = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "handover_plans.json")))
    rows, seen = [], set()
    counts = dict.fromkeys(["with a large final payment", "with official data", "inspections give a date", "finishing in the window"], 0)
    for title, dev, due, _, _, _, place, loc, url, plans in lines(f"{out}/plans.json"):
        shares = [tuple(checked[title][:2])] if title in checked else [s for s in map(owed, plans) if s]
        if not shares:
            continue
        at, after = min(shares, key=sum)                # several plans on offer: keep the smallest amount owed
        if at + after < MIN_SHARE:
            continue
        counts["with a large final payment"] += 1
        hit = match(m, title, place)
        d = hit and dd.get(hit["slug"])
        if not d or d[0] in seen:
            continue
        seen.add(d[0])
        counts["with official data"] += 1
        slug, name, status, _, units, homes, _, _, inspections, years, sizes, psf, through = d
        f = finish(status, inspections, today)
        if not f:
            continue
        counts["inspections give a date"] += 1
        done, when, basis = f
        if not start <= when <= end:
            continue
        counts["finishing in the window"] += 1
        sold = sum(y[1] for y in years if y[0] >= today.year - 5)       # older sales under the name are another life of the plot
        sold = min([sold] + [n for n in (units, homes) if n])           # the register counts resales too
        known = [y for y in years if y[0] >= today.year - 5 and y[2] and y[3]]
        fits = [s for s in sizes if HOMES.search(s[0]) and PRICE[0] <= s[1] <= PRICE[1]]
        if sold < MIN_SOLD or not known or not fits:
            continue
        n = sum(y[1] for y in known)
        cost, paid = (sum(y[1] * y[i] for y in known) / n for i in (2, 3))
        rows.append({"title": title, "dev": dev or "", "listed": due, "done": done, "when": when, "basis": basis, "place": place, "loc": loc,
                     "url": "https://www.propertyfinder.ae" + url, "slug": slug, "at": at, "after": after, "sold": sold, "cost": cost,
                     "each": cost * at / 100, "total": sold * cost * at / 100, "plan": title in checked, "gain": psf / paid - 1 if psf else None,
                     "fits": fits, "through": through, "known": bool(KNOWN.search(dev or ""))})
    rows.sort(key=lambda r: -r["total"])
    return rows, counts


HEAD = ["Rank", "Project", "Developer", "Well-known developer", "Area", "Status", "Likely finish", "Site inspection", "Date on the portal",
        "Due at handover %", "Due after handover %", "Plan checked", "Homes sold", "Typical price paid AED", "Owed at handover per home AED", "Owed at handover, whole project AED M",
        "Price now vs paid %", "Sold price AED, 2-4 beds", "Resale ads now (2-4 beds)", "Ads with seller pressure",
        "Lowest ad AED", "Lowest ad is", "Lowest ad link", "Brokers to call (ads there)", "Broker phones", "Agents on those ads", "Project page"]


def table(out, rows):
    ads = {}
    for a in (a for f in sorted(glob.glob(f"{out}/ads_*.json")) for a in lines(f)):
        ads.setdefault(a[0], []).append(a)
    result = []
    for r in rows[:TOP]:
        mine = {}
        for a in ads.get(r["loc"], []):
            if a[1] is None or not a[6]:
                continue
            _, _, url, kind, beds, size, price, pressure, listed, agency, phone, email, agent, _ = a
            key = (beds, round((size or 0) / 10), price)              # the same home from several agents counts once
            mine.setdefault(key, {"url": url, "kind": kind, "beds": beds, "size": size, "price": price, "pressure": False, "by": []})
            mine[key]["pressure"] |= bool(pressure)
            mine[key]["by"].append((agency, phone, agent))
        homes = sorted(mine.values(), key=lambda h: h["price"])
        fit = [h for h in homes if PRICE[0] <= h["price"] <= PRICE[1]]
        brokers = {}
        for h in homes:
            for agency, phone, agent in set(h["by"]):
                b = brokers.setdefault(agency, {"n": 0, "phone": phone, "agents": {}})
                b["n"] += 1
                b["agents"][agent] = b["agents"].get(agent, 0) + 1
        best = sorted((b for b in brokers.items() if b[0]), key=lambda b: -b[1]["n"])[:3]
        low = fit[0] if fit else None
        result.append([
            len(result) + 1, r["title"], r["dev"], "yes" if r["known"] else "", (r["place"].split(",") + [""])[1],
            "finished" if r["done"] else "building", r["when"].strftime("%b %Y"), r["basis"], datetime.date.fromisoformat(r["listed"]).strftime("%b %Y"),
            r["at"] / 100, r["after"] / 100, "yes" if r["plan"] else "portal only", r["sold"], round(r["cost"], -4), round(r["each"], -4), round(r["total"] / 1e6),
            None if r["gain"] is None else round(r["gain"], 2),
            "; ".join(f"{s[0].split('-')[0] + '-bed' if s[0][0].isdigit() else 'houses'} {s[1]:,.0f} ({s[3]} sales)" for s in r["fits"]),
            len(homes), sum(h["pressure"] for h in homes), low and low["price"], low and f"{low['beds']}-bed, {low['size']:,.0f} sqft", low and low["url"],
            "; ".join(f"{n} ({b['n']})" for n, b in best), "; ".join(b["phone"] for _, b in best if b["phone"]),
            "; ".join(max(b["agents"], key=b["agents"].get) for _, b in best), r["url"]])
    with open(f"{out}/handover.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEAD)
        w.writerows([["" if v is None else "'" + v if isinstance(v, str) and re.match(r"\+?\d[\d-]*(;|$)", v) else v for v in x] for x in result])
    return result


if __name__ == "__main__":
    out, what = sys.argv[1], sys.argv[2]
    if what == "slugs":
        m = Matcher(load_projects(f"{out}/dld_list.json"))
        hits = {h["slug"] for p in lines(f"{out}/plans.json") for h in [match(m, p[0], p[6])] if h}
        print(json.dumps(sorted(hits), separators=(",", ":")))
    else:
        rows, counts = ranked(out)
        if what == "pick":
            print(json.dumps([r["loc"] for r in rows[:TOP + 10]], separators=(",", ":")))
        elif what == "table":
            result = table(out, rows)
            print(json.dumps({**counts, "ranked": len(rows), "written": len(result), "homes": sum(r[12] for r in result), "owed AED M": sum(r[15] for r in result)}))
        else:
            sys.exit(__doc__)
