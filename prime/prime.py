"""Ranks prime waterfront homes in Dubai and Abu Dhabi and estimates what a cash buyer could pay.

python3 prime.py         ->  out/ranked.json, every prime home with its estimate
python3 prime.py tables  ->  out/homes.csv (the shortlist in picks.json) and out/longer.csv

Inputs in out/: homes_*.json (one line per home), details_*.json (ad pages), adrec_*.json (Abu Dhabi registered
sales, with who sold), fam_*.json (Dubai registered sales, with who sold). built.csv holds the last official site inspection of each project.
"""
import csv, glob, json, os, re, statistics as st, sys
from collections import Counter, defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'offplan'))
from dld_match import read_saved

OUT = os.path.join(HERE, 'out')
TODAY = date.fromisoformat(os.environ.get('AS_OF', date.today().isoformat()))
HOMES = {'Apartment', 'Penthouse', 'Villa', 'Townhouse', 'Duplex', 'Bungalow'}
# How prime the address is, 1 to 5. Inland and secondary areas score low on purpose.
TIER = {'Palm Jumeirah': 5, 'Jumeirah Bay Island': 5, 'Jumeirah Bay': 5, 'Bluewaters': 4, 'Dubai Harbour': 4, 'Palm Jebel Ali': 4, 'La Mer': 4,
        'Pearl Jumeirah': 5, 'Jumeirah': 4, 'Umm Suqeim': 4, 'The World Islands': 3, 'Emirates Hills': 4, 'Dubai Hills Estate': 3,
        'Business Bay': 3, 'Dubai Marina': 3, 'Jumeirah Beach Residence': 4, 'Al Sufouh': 3, 'Dubai Creek Harbour (The Lagoons)': 3, 'Dubai Islands': 3,
        'Mina Rashid': 3, 'Maritime City': 3, 'Dubai Design District': 2, 'Mohammed Bin Rashid City': 3, 'The Oasis by Emaar': 2,
        'Saadiyat Island': 5, 'Nurai Island': 5, 'Al Hudayriat Island': 4, 'Al Jubail Island': 4, 'Yas Island': 3, 'Ramhan Island': 3,
        'Fahid Island': 4, 'Al Reem Island': 3, 'Al Maryah': 3, 'Al Maryah Island': 3, 'Ghantoot': 3, 'Al Bateen': 4}
BEACH = re.compile(r'beach\s?front|private beach|direct beach|full (sea|ocean)|sea\s?front|(sea|ocean|gulf|atlantis|burj al arab)', re.I)
# ADREC names the districts and projects its own way.
DISTRICT = {'Saadiyat Island': 'Al Saadiyat Island', 'Nurai Island': 'Nourai Island', 'Al Hudayriat Island': 'Al Hidayriyyat',
            'Al Maryah': 'Al Maryah Island', 'Ghantoot': 'Ghadeer Al Tayr', 'Al Raha Beach': 'Al Rahah'}
NOISE = re.compile(r'\b(the|by|aldar|al|island|phase|villas?|residences?|saadiyat|yas|hudayriyat|hudayriat|abu|dhabi|and|at|of)\b|[^a-z0-9 ]')


def lines(pattern):
    seen = {}
    for f in sorted(glob.glob(os.path.join(OUT, pattern))):
        for x in read_saved(f).split('\n'):
            if x.strip():
                r = json.loads(x)
                seen[json.dumps(r[0] if pattern.startswith(('homes', 'det')) else r)] = r
    return list(seen.values())


def words(name):
    return frozenset(NOISE.sub(' ', (name or '').lower()).split())


def tier(path):
    return max((TIER.get(p, 0) for p in path), default=0)


def quality(r):
    """0 to 100: address, then water, then an open view. 'Partial' or road views lose points."""
    water, view, partial = r[9], r[10], r[11]
    q = tier(r[6]) * 9
    q += 30 if BEACH.search(water) else 18 if water else 0
    q += 25 if view else 8 if 'view' in water else 0
    return max(0, q - (20 if partial else 0))


def homes():
    """(ad, agencies, highest ask, first listed) for each home, already one line per home."""
    return [(r[:19], r[19], r[20], r[21]) for r in lines('homes_*.json') if r[2] in HOMES and 5e6 <= r[5] <= 75e6]


def pool_dubai(details, found):
    """Registered sales (date, price, size, who sold), by building and by development. An ad page shows only the last five and not
    who sold, so each is looked up in fam_*.json by date and price; the building names learned that way bring in its other 2026 sales."""
    fam = [x for x in lines('fam_*.json') if x[3] and x[4] and x[5]]          # no bedrooms means a plot of land
    seller, place = {}, {}
    for x in fam:
        seller[x[6], round(x[3])] = x[7]
        place[x[6], round(x[3])] = x[0]
    pool, names = defaultdict(set), defaultdict(Counter)
    for h in found:
        r, d = h[0], details.get(h[0][1])
        for s in (d[7] if d and d[1] else []):
            if s[1] and s[2]:
                k = s[0], round(s[1])
                for level in [r[6][-1]] + ([r[6][-2]] if len(r[6]) > 4 else []):
                    pool[level].add((s[0], s[1], s[2], seller.get(k, '')))
                    if k in place and abs(s[2] / next(x[4] for x in fam if (x[6], round(x[3])) == k) - 1) < .02:
                        names[level][place[k]] += 1
    by_place = defaultdict(list)
    for x in fam:
        by_place[x[0]].append((x[6], x[3], x[4], x[7]))
    for level, c in names.items():
        for name, n in c.items():
            if n >= .3 * max(c.values()):
                have = {(d, round(a)) for d, a, *_ in pool[level]}
                pool[level] |= {t for t in by_place[name] if (t[0], round(t[1])) not in have}
    return pool


def pool_abu_dhabi():
    pool = defaultdict(lambda: defaultdict(list))
    for x in lines('adrec_*.json'):
        pool[x[1]][x[3]].append(x)
    return pool


# The ad site's name -> the official register's names, where the words alone do not match.
OFFICIAL = {'HIDD Al Saadiyat': r'^Hidd Al Saadiyat', 'Mamsha Al Saadiyat': r'^Mamsha Al Saadiyat', 'Nobu Residences': r'^Nobu Residences',
            'The Arthouse': r'The Arthouse$', 'The Source': r'- The Source$|The Source Residences', 'The Source II': r'The Source Residences',
            'The Source Terraces': r'The Source Terraces', 'Nawayef West': r'^Nawayef West', 'Nawayef East': r'^Nawayef East',
            'Bashayer Villas': r'^Bashayer Villas', 'Ramhan Island Villas': r'^Ramhan Island', 'Saadiyat Beach Residences': r'^Saadiyat Beach Residences',
            'The Dunes': r'The Dunes$', 'Nurai Resort': r'^Nurai', 'Water Villas': r'^Nurai', 'Ain Al Maha': r'Ain Al Maha', 'Al Sidr': r'Al Sidr$',
            'Saadiyat Lagoons': r'^Saadiyat Lagoons', 'Saadiyat Lagoons Phase 2': r'^Saadiyat Lagoons - Phase 2', 'Mamsha Gardens': r'^Mamsha Gardens',
            'Louvre Abu Dhabi Residences': r'^Louvre Residences', 'Waldorf Astoria Residences': r'Waldorf', 'Seamont Autograph Collection Residences': r'^Seamont',
            'Hudayriyat Golf Estates': r'^Hudayriyat Golf Estates - Villas'}
BEDS = {'studio': 0, '1 bed': 1, '2 beds': 2, '3 beds': 3, '4 beds': 4, '5 beds': 5, '5+ beds': 5, '6+ beds': 6}


def abu_dhabi_sales(r, adrec):
    """Sales in the same project with the same number of bedrooms (sizes are measured differently, so beds must agree too)."""
    pool = next((adrec[DISTRICT.get(p, p)] for p in r[6][1:] if DISTRICT.get(p, p) in adrec), {})
    rule = next((OFFICIAL[p] for p in reversed(r[6]) if p in OFFICIAL), None)
    if rule:
        names = [n for n in pool if re.search(rule, n)]
    else:
        want = [w for w in map(words, r[6][1:]) if w]
        like = lambda n: max((len(words(n) & w) / len(words(n) | w) for w in want), default=0)
        best = max(pool, key=like, default=None)
        names = [best] if best and like(best) >= 0.6 else []
    villa, beds = r[2] in ('Villa', 'Townhouse'), min(int(r[3]) if str(r[3]).isdigit() else 9, 6)
    size = 8 if villa else 7                           # villa ads give the plot, apartment ads the home
    return [(x[0], x[6] / (x[9] or 1), x[size], {'secondary': 'Owner', 'primary': 'Developer'}.get(str(x[11]).lower(), '')) for n in names for x in pool[n]
            if x[size] and x[10] and not x[4].startswith('plot') and ('villa' in x[4]) == villa and BEDS.get(x[5], beds) in (beds, beds if beds < 6 else 6)]


def comps(r, dubai, adrec):
    """Registered sales of like-size homes in the last year: same building or frond (Dubai), same project (Abu Dhabi).
    Owner resales come first. A developer's own sales are at its price list, often on a payment plan, so they only fill in."""
    since = TODAY.replace(year=TODAY.year - 1).isoformat()
    if r[6][0] == 'Dubai':                             # the same floor plan first, then like sizes in the building, then the development
        tries = [(dubai[r[6][-1]], .02, 1), (dubai[r[6][-1]], .15, 1)] + ([(dubai[r[6][-2]], .15, 0)] if len(r[6]) > 4 else [])
    else:
        tries = [(abu_dhabi_sales(r, adrec), .05, 1), (abu_dhabi_sales(r, adrec), .15, 1)]

    def like(source, near):
        s = [x for x in source if x[0] >= since and abs(x[2] / r[4] - 1) <= near]
        if len(s) >= 4:                                # drop part-shares, gifts and typing errors
            m = st.median(x[1] / x[2] for x in s)
            s = [x for x in s if .6 < x[1] / x[2] / m < 1.8]
        return s
    found = [(like(source, near), near, same) for source, near, same in tries]
    done = r[7].startswith('completed')                # in a finished building, a sale with no seller named is taken as an owner's
    owner = [([x for x in s if x[3] == 'Owner' or done and not x[3]], near, same) for s, near, same in found]
    s, near, same = next((t for t in owner if len(t[0]) >= 3), None) or next((t for t in owner if len(t[0]) == 2 and t[2]), None) \
        or next((t for t in found if len(t[0]) >= 3), found[-1])
    if same and not any(x[3] == 'Owner' for x in s):   # a single owner resale is still worth showing
        s = list({*s, *owner[1][0]})
    # Port de La Mer and Balqis mix very different homes under one name.
    exact = same and near < .1 and r[6][-1] not in ('Port de La Mer', 'Balqis Residences')
    return sorted(s, reverse=True), exact


def estimate(r, c, exact, group):
    """What a cash buyer could pay: the market's usual gap to the ask, then the evidence from sales."""
    best, agents, high, first = group
    ask, days = r[5], (TODAY - date.fromisoformat(r[8])).days if r[8] else 0
    reasons, push = [], 0.0
    if days >= 150: push += .03; reasons.append(f'advertised {days} days')
    elif days >= 75: push += .015; reasons.append(f'advertised {days} days')
    if r[12]: push += .02; reasons.append('ad says "' + r[12].split(', ')[0] + '"')
    if high > ask * 1.03: push += .01; reasons.append(f'another agent asks AED {high/1e6:.1f}M')
    usual = ask * (1 - .065 - push)                    # Property Finder, Nov 2026: buyers paid 4.5 to 9% below the ask
    if not c:
        return dict(value=None, target=usual, open=usual * .94, solid='Rough', n=0, owners=0, reasons=reasons)
    psf = [a / z for _, a, z, _ in c]
    value = st.median(psf) * r[4]
    spread = (max(psf) - min(psf)) / st.median(psf) if len(psf) < 4 else (st.quantiles(psf, n=4)[2] - st.quantiles(psf, n=4)[0]) / st.median(psf)
    solid = 'Solid' if len(c) >= (3 if exact else 6) and spread <= (.15 if exact else .25) else 'Fair' if len(c) >= 3 and spread <= .45 else 'Rough'
    if solid == 'Solid' and (TODAY - date.fromisoformat(c[0][0])).days > 180:
        solid = 'Fair'                                 # prices are moving, so six months without a sale is not solid
    owners = sum(x[3] == 'Owner' for x in c)
    if owners < 2 and (not r[7].startswith('completed') or any(x[3] == 'Developer' for x in c)):
        solid = 'Rough'                                # nobody but the developer has shown what these homes fetch
    elif owners == 2 and solid == 'Solid':
        solid = 'Fair'
    target = usual if value >= usual else max((usual + value) / 2, ask * .80)
    d, a, z, _ = c[0]                                     # a fresh sale of the same floor plan below that is the best argument there is
    if exact and (TODAY - date.fromisoformat(d)).days <= 75 and a / z * r[4] < target:
        target = max((target + a / z * r[4]) / 2, ask * .80)
        reasons.append(f'the last like sale was AED {a/1e6:.1f}M')
    if value > ask * 1.25:
        reasons.append('asks over 20% less than recent sales, so check it is real')
    return dict(value=value, target=target, open=min(target * .94, max(value * .95, ask * .75)), solid=solid, n=len(c), owners=owners, spread=spread, exact=exact, sales=c[:6], reasons=reasons)


def main():
    found = homes()
    good = [h for h in found if quality(h[0]) >= 60]
    print(len(found), 'homes', len(good), 'prime')
    det = {d[0]: d for d in lines('details_*.json')}
    dubai, adrec = pool_dubai(det, found), pool_abu_dhabi()
    out = []
    for h in good:
        r = h[0]
        d = det.get(r[1])
        if d and not d[1]:
            continue                                   # the ad is gone
        e = estimate(r, *comps(r, dubai, adrec), h)
        e.update(id=r[0], url='https://www.propertyfinder.ae' + r[1], city=r[6][0], area=r[6][1], place=' / '.join(r[6][2:]) or r[6][1], type=r[2], beds=r[3], size=r[4], ask=r[5],
                 status=r[7], water=r[9], view=r[10], q=quality(r), agency=r[15], agent=r[17], title=r[18], listed=r[8] or h[3], agents=h[1],
                 plot=d[3] if d else None, drop=d[4] if d else 0, text=d[8] if d else '')
        e['gap'] = e['value'] / e['ask'] - 1 if e['value'] else None
        out.append(e)
    out.sort(key=lambda e: -score(e))
    json.dump(out, open(os.path.join(OUT, 'ranked.json'), 'w'))
    print(len(out), 'ranked')


def score(e):
    """Quality first, then price: a home asking no more than recent sales gains, one asking far more loses."""
    if e['gap'] is None:
        return e['q'] - 25
    weight = {'Solid': 1, 'Fair': .75, 'Rough': .35}[e['solid']]
    if e['gap'] > .25:
        return e['q'] - 30                             # bait, a different unit, or part of the price: not a bargain until checked
    return e['q'] + 120 * weight * max(-.35, min(.2, e['gap']))


COLUMNS = ['Rank', 'City', 'Home', 'Type', 'Beds', 'Size (sq ft)', 'Size is', 'Status', 'Asking (AED)', 'Asking (USD)', 'Recent sales, middle price (AED)',
           'Likely price (AED)', 'Opening offer (AED)', 'Likely off asking', 'How solid', 'Like sales in 12 months', 'Why it made the list', 'What to check', 'Latest like sales',
           'Days advertised', 'Listed by', 'Ad', 'Of which owner resales', 'Built at last inspection']


def tidy(name):
    name = re.sub(r'\s*-?\s*(SOLE PROPRIETORSHIP|BRANCH OF ABU DHABI|- BRANCH)?\s*(L\.?L\.?C\.?|LTD)?\.?\s*$', '', name.strip()).strip(' -')
    return name.title() if name.isupper() and len(name) > 12 else name


def built(e):
    """The last official inspection of the project. It wins over the ad's own label, which is often wrong."""
    rows = csv.DictReader(open(os.path.join(HERE, 'built.csv')))
    x = next((x for x in rows if re.search(x['home'], e['place'] + ' / ' + e['area'])), None)
    if x:
        return 'Finished' if x['built'] == '100%' else 'Off-plan resale', f"{x['built']}, {x['inspected']}"
    done = e['status'].startswith('completed')
    return 'Finished' if done else 'Off-plan resale', 'Finished' if done else ''


def row(e, rank, why='', check=''):
    r5 = lambda x: round(x / 5e4) * 50000 if x else ''
    villa = e['type'] in ('Villa', 'Townhouse')
    *_, up, leaf = [''] + e['place'].split(' / ')
    place = ', '.join(dict.fromkeys(p for p in (leaf, '' if up in leaf else up, e['area']) if p))
    return [rank, e['city'], place, e['type'], e['beds'], round(e['size']), 'Plot' if villa else 'Home', built(e)[0],
            round(e['ask']), int(round(e['ask'] / 3.6725, -3)), r5(e['value']), r5(e['target']), r5(e['open']), round(1 - e['target'] / e['ask'], 3), e['solid'], e['n'], why, check,
            '; '.join(f"{date.fromisoformat(d).strftime('%b %Y')}: {a/1e6:.1f}M{' ' + who[0].lower() + who[1:] if who else ''}" for d, a, _, who in e.get('sales', [])[:4]),
            (TODAY - date.fromisoformat(e['listed'])).days, tidy(e['agency']), e['url'], e['owners'], built(e)[1]]


def tables():
    """homes.csv: the hand-checked shortlist in picks.json. longer.csv: the next best that have sales to compare with."""
    ranked = json.load(open(os.path.join(OUT, 'ranked.json')))
    by_id, picks = {e['id']: e for e in ranked}, json.load(open(os.path.join(HERE, 'picks.json')))
    for i, _, _, *fix in picks:                        # a hand-set estimate, where the sales need reading one by one
        by_id[i].update(*fix)
    chosen = [row(by_id[i], n + 1, why, check) for n, (i, why, check, *_) in enumerate(picks)]
    rest = [e for e in ranked if e['id'] not in {p[0] for p in picks} and e['solid'] != 'Rough' and -.15 <= e['gap'] <= .25 and e['ask'] >= 8e6 and e['q'] >= 66
            and e['status'] != 'off_plan_primary'][:100]
    for name, rows in (('homes.csv', chosen), ('longer.csv', [row(e, n + 1) for n, e in enumerate(rest)])):
        head = COLUMNS if name == 'homes.csv' else [c for c in COLUMNS if c not in ('Why it made the list', 'What to check')]
        keep = [COLUMNS.index(c) for c in head]
        with open(os.path.join(OUT, name), 'w', newline='') as f:
            w = csv.writer(f); w.writerow(head); w.writerows([[r[k] for k in keep] for r in rows])
        print(name, len(rows))


if __name__ == '__main__':
    tables() if sys.argv[1:] == ['tables'] else main()
