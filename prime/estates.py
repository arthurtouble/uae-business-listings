"""Family estates: large villas on 10,000 sq ft of land or more in Dubai and Abu Dhabi, judged by the price of the land.

python3 estates.py         ->  out/estates.json, every villa in the chosen areas with its estimate
python3 estates.py tables  ->  out/estates.csv, the hand-checked shortlist in estate_picks.json

Inputs in out/: estates_*.json (ads), land_*.json (Dubai villa and plot sales, with who sold), adrec_*.json (Abu Dhabi sales).
Large villas are registered by plot, so everything compares by price per sq ft of plot, for plots within 25% of the size.
"""
import csv, json, os, re, sys
from collections import defaultdict
from datetime import date

import prime as P

# Ad site's place -> names in the registers. Areas that are not here are left out on purpose: far inland, or closed to foreign buyers.
DUBAI = {'Emirates Hills': r'^Emirates Hills', 'Emerald Hills': r'^Emerald Hills', 'Golf Place 2': r'^Golf Place 2', 'Golf Place 1': r'^Golf Place 1', 'Majestic Vistas': r'^Majestic Vistas',
         'The Fairway': r'^(The Fairway At|Fairway Vistas)', 'Fairway Vistas': r'^(The Fairway At|Fairway Vistas)', 'The Parkway': r'^(The Parkway|Parkway Vistas)', 'Parkway Vistas': r'^(The Parkway|Parkway Vistas)',
         'Hills View': r'Hills View', 'Eden Hills': r'^Eden Hills', 'Address Hillcrest': r'^Address Hillcrest', 'Pearl Jumeirah': r'^Pearl Jumeirah', 'Jumeirah Bay': r'Jumeirah Bay|Jumeira Bay',
         'District One West': r'District One West|District 1 West', 'District One': r'^District (One|1)(?! West)', 'Jasmine Leaf': r'^Jasmine Leaf', 'Desert Leaf': r'^Desert Leaf', 'Silk Leaf': r'^Silk Leaf',
         'The Reserve': r'^The Reserve', 'The Nest': r'^The Nest', 'The Collection': r'^The Collection', 'Lunaria': r'^Lunaria', 'Les 8': r'^Les 8', 'Redwood Avenue': r'^Redwood Avenue', 'Olive Point': r'^Olive Point',
         'Lime Tree Valley': r'^Lime Tree', 'Sanctuary Falls': r'^Sanctuary Falls', 'Signature Mansions': r'^Signature Mansions', 'Lanai Island': r'^Lanai', 'Elysian Mansions': r'^Elysian', 'Alaya': r'^Alaya',
         'Serenity Mansions': r'^Serenity', 'Harmony': r'^Harmony', 'Meadows': r'^Meadows', 'Frond': None}
ABU = {'HIDD Al Saadiyat': r'^Hidd Al Saadiyat', 'Jawaher Saadiyat': r'^Jawaher', 'Murjan Al Saadiyat': r'^Murjan', 'Saadiyat Beach Villas': r'^Saadiyat Beach (Villas|District)', 'St. Regis': r'St\.? ?Regis',
       'Four Seasons Private Residences': r'^Four Seasons', 'Wilds': r'Wilds', 'Saadiyat Lagoons': r'^Saadiyat Lagoons', 'Saadiyat Reserve': r'^Saadiyat Reserve', 'West Yas': r'^West Yas', 'Yas Acres': r'^(Yas Acres|Lea)',
       'Yas Riva': r'^Yas Riva', 'Nareel Island': r'^Nareel', 'Nurai Resort': r'^Nurai', 'Water Villas': r'^Nurai', 'Nawayef West': r'^Nawayef West', 'Nawayef East': r'^Nawayef East', 'Bashayer': r'^Bashayer',
       'Golf Estates': r'^Hudayriyat Golf Estates', 'Yamm': r'^Yamm', 'Bada Al Jubail': r'^Bada', 'Al Jubail Island': r'^Jubail Island', 'Ramhan Island': r'^Ramhan'}


def ads():
    seen = {}
    for x in P.lines('estates_*.json'):
        if x[3] and x[4] and 1e4 <= x[3] <= 1.2e5 and x[4] <= 1e8:
            seen[x[0]] = x
    groups = defaultdict(list)
    for x in sorted(seen.values(), key=lambda x: x[4]):
        near = next((g for g in groups if g[0] == tuple(x[5]) and abs(g[1] / x[3] - 1) < .01), (tuple(x[5]), x[3]))
        groups[near].append(x)
    return list(groups.values())


def sales():
    out = {'Dubai': [], 'Abu Dhabi': []}
    for x in P.lines('land_*.json') + [x for x in P.lines('fam_*.json') if 'Frond' in x[0]]:
        if x[3] > 5e6 and x[4]:
            out['Dubai'].append((x[0], x[6], x[3], x[4], x[7]))
    for x in P.lines('adrec_*.json'):
        if 'villa' in x[4] and 'attached' not in x[4] and x[8] and x[9]:
            out['Abu Dhabi'].append((x[3], x[0], x[6] / x[9], x[8], {'secondary': 'Owner', 'primary': 'Developer'}.get(str(x[11]).lower(), ''), x[1], x[4]))
    return out


def comps(x, book):
    city, leafs = x[5][0], list(reversed(x[5][1:]))
    if 'Palm Jebel Ali' in x[5]:
        m = re.search(r'Frond (\w)$', x[5][-1])
        rule = rf'Jebel Ali Frond {m[1]},' if m else None
    else:
        rule = next((r for l in leafs for k, r in (DUBAI if city == 'Dubai' else ABU).items() if r and k in l), None)
    if not rule:
        return None
    since = P.TODAY.replace(year=P.TODAY.year - 1).isoformat()
    built = [s for s in book[city] if re.search(rule, s[0]) and s[1] >= since and .75 <= s[3] / x[3] <= 1.25 and not (len(s) > 6 and s[6].startswith('plot') and not x[6].startswith('off'))]
    if len(built) >= 4:
        m = P.st.median(s[2] / s[3] for s in built)
        built = [s for s in built if .4 < s[2] / s[3] / m < 2.5]        # gifts, part-shares and typing errors
    owner = [s for s in built if s[4] == 'Owner']
    return sorted(((s[1], s[2], s[3], s[4]) for s in (owner if len(owner) >= 2 else built)), reverse=True)


def main():
    book, out = sales(), []
    for g in ads():
        x = g[0]
        c = comps(x, book)
        if c is None:
            continue
        text = ' '.join(a[9] + ' ' + a[10] for a in g)
        motive = re.search(r'price (drop|reduc)\w*|reduced|motivated|urgent|must sell|below market|negotiable|quick sale|vacant', text, re.I)
        r = [x[0], x[1], 'Villa', x[2], x[3], x[4], x[5], x[6], min(a[7] for a in g), '', '', '', motive[0].lower() if motive else '']
        e = P.estimate(r, c, False, (r, len(g), max(a[4] for a in g), r[8]))
        e.update(id=x[0], url='https://www.propertyfinder.ae' + x[1], city=x[5][0], area=x[5][1], place=' / '.join(x[5][2:]) or x[5][1], type='Villa', beds=x[2], size=x[3], ask=x[4], status=x[6], listed=r[8],
                 agency=x[8], agents=len({a[8] for a in g}), title=x[9], text=x[10], ids=[a[0] for a in g], gap=e['value'] / x[4] - 1 if e['value'] else None)
        out.append(e)
    out.sort(key=lambda e: -(e['gap'] or -1))
    json.dump(out, open(os.path.join(P.OUT, 'estates.json'), 'w'))
    print(len(out), 'villas compared')


COLUMNS = ['Rank', 'City', 'Home', 'Beds', 'Plot (sq ft)', 'House (sq ft)', 'Status', 'Asking (AED)', 'Asking (USD)', 'Likely price (AED)', 'Opening offer (AED)', 'Likely off asking',
           'Asking per sq ft of plot', 'Recent sales per sq ft of plot', 'How solid', 'Like sales in 12 months', 'Of which owner resales', 'Why it made the list', 'What to check', 'Latest like sales',
           'Built at last inspection', 'Days advertised', 'Listed by', 'Ad', 'WhatsApp']


def tables():
    by = {i: e for e in json.load(open(os.path.join(P.OUT, 'estates.json'))) for i in e['ids']}
    ad = {re.search(r'-(\d+)\.html', x[0])[1]: x for x in P.lines('edetails_*.json') if x[1]}
    rows = []
    for n, (i, why, check, *fix) in enumerate(json.load(open(os.path.join(P.HERE, 'estate_picks.json'))), 1):
        e = {**by[i], **(fix[0] if fix else {})}
        r = dict(zip(P.COLUMNS, P.row(e, n, why, check)))
        r.update({'Plot (sq ft)': round(e['size']), 'House (sq ft)': ad[i][2] or '', 'Asking per sq ft of plot': round(e['ask'] / e['size']),
                  'Recent sales per sq ft of plot': round(e['value'] / e['size']) if e['value'] else '', 'Ad': by[i]['url'], 'WhatsApp': ad[i][8] or ''})
        rows.append([r[c] for c in COLUMNS])
    with open(os.path.join(P.OUT, 'estates.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(COLUMNS); w.writerows(rows)
    print('estates.csv', len(rows))


if __name__ == '__main__':
    tables() if sys.argv[1:] == ['tables'] else main()
