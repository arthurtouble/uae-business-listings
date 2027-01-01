"""Family estates in the prime places the user named on 27 Dec 2026, judged by the price of the land.

An estate: 5 bedrooms or more on 10,000 sq ft of land, or on 7,000 where the villa stands on its own beach.

python3 estates.py         ->  out/estates.json, every villa in the chosen areas with its estimate
python3 estates.py new     ->  prints homes not in seen_estates.json and price cuts of 5% or more, then records them as seen
python3 estates.py tables  ->  out/estates.csv for the sheet and /mnt/project-files/property/estates.json for the home page,
                               from the hand-checked estate_picks.json: [ad id, why, what to check, hand-set values, first seen]

Inputs in out/: estates_*.json (ads), land_*.json (Dubai villa and plot sales, with who sold), adrec_*.json (Abu Dhabi sales).
Large villas are registered by plot, so everything compares by price per sq ft of plot, for plots within 25% of the size.
"""
import csv, json, os, re, sys
from collections import defaultdict
from datetime import date

import prime as P

# Ad site's place -> names in the registers. Areas that are not here are left out on purpose: far inland, or closed to foreign buyers.
DUBAI = {'Emirates Hills': r'^(Emirates Hills|Al Hambra)', 'Palm Hills': r'^Palm Hills', 'Zuha Island': r'^Zuha', 'Amali Island': r'^Amali', 'Emerald Hills': r'^Emerald Hills', 'Golf Place 2': r'^Golf Place 2', 'Golf Place 1': r'^Golf Place 1', 'Majestic Vistas': r'^Majestic Vistas',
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


PLACES = ('Emirates Hills', 'Dubai Hills Estate', 'Palm Jebel Ali', 'Palm Jumeirah', 'Jumeirah', 'The World Islands', 'Dubai Islands', 'Saadiyat Island', 'Al Hudayriat Island', 'Nurai Island', 'Ramhan Island')
PAGE = '/mnt/project-files/property/estates.json'
PLACES_TEXT = 'Emirates Hills, Dubai Hills, Palm Jebel Ali, Palm Jumeirah, Pearl Jumeirah, Jumeirah Bay, Dubai Islands and the World Islands in Dubai. Saadiyat, Hudayriyat, Nurai and Ramhan in Abu Dhabi.'
OWN_BEACH = ('Beach Collection', 'Coral Collection', 'Signature Villas', 'Garden Homes', 'Custom Villas', 'Jumeirah Bay Island', 'Pearl Jumeirah', 'HIDD Al Saadiyat', 'Nurai Resort', 'Water Villas', 'Bay Villas', 'Ramhan Island Villas')
UNBUILT = ('Palm Jebel Ali', 'Al Hudayriat Island')      # nothing there has been handed over, whatever an ad says: check each month
OPEN_JUMEIRAH = ('Pearl Jumeirah', 'Jumeirah Bay Island', 'La Mer', 'Port de La Mer', 'Jumeirah Asora Bay')      # the rest is closed to foreign buyers


def estate(x):
    beds = 9 if str(x[2]).endswith('+') else int(x[2]) if str(x[2]).isdigit() else 0
    beach = any(p.startswith(b) for p in x[5] for b in OWN_BEACH)
    return x[5][1] in PLACES and beds >= 5 and (7e3 if beach else 1e4) <= (x[3] or 0) <= 1.2e5 and 1.5e7 <= (x[4] or 0) <= 1e8 \
        and (x[5][1] != 'Jumeirah' or any(p.startswith(o) for p in x[5] for o in OPEN_JUMEIRAH))


def listings():
    out = P.lines('estates_*.json')
    for x in out:
        if x[5][1] in UNBUILT and x[6].startswith('completed'):
            x[6] = 'off_plan'
    return out


def ads():
    seen = {x[0]: x for x in listings() if estate(x)}
    groups = defaultdict(list)
    for x in sorted(seen.values(), key=lambda x: x[4]):
        near = next((g for g in groups if g[0] == tuple(x[5]) and abs(g[1] / x[3] - 1) < .01), (tuple(x[5]), x[3]))
        groups[near].append(x)
    return list(groups.values())


def sales():
    out = {'Dubai': [], 'Abu Dhabi': []}
    for x in P.lines('land_*.json') + [x for x in P.lines('fam_*.json') if 'Frond' in x[0] or 'Zuha' in x[0]]:
        if x[3] > 5e6 and x[4]:
            out['Dubai'].append((x[0], x[6], x[3], x[4], x[7]))
    for x in P.lines('adrec_*.json'):
        if 'villa' in x[4] and 'attached' not in x[4] and x[8] and x[9]:
            out['Abu Dhabi'].append((x[3], x[0], x[6] / x[9], x[8], {'secondary': 'Owner', 'primary': 'Developer'}.get(str(x[11]).lower(), ''), x[1], x[4]))
    return out


def comps(x, book):
    city, leafs = x[5][0], list(reversed(x[5][1:]))
    if 'Palm Jumeirah' in x[5]:
        m = re.search(r'^(Garden Homes|Signature Villas|Custom Villas)', ' / '.join(x[5][2:3]))
        rule = rf'^{m[1]}' if m else None               # fronds are pooled: one frond has too few sales in a year
    elif 'Palm Jebel Ali' in x[5]:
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


def new():
    """A home is one place and one plot size, because agents post the same home again under new ad numbers.
    So a second villa on an identical plot in the same street shows only if it asks 5% less than the first."""
    path, today = os.path.join(P.HERE, 'seen_estates.json'), P.TODAY.isoformat()
    seen = json.load(open(path)) if os.path.exists(path) else []
    first_run = not seen
    for e in sorted(json.load(open(os.path.join(P.OUT, 'estates.json'))), key=lambda e: e['ask']):
        place = e['area'] + ' / ' + e['place']
        s = next((s for s in seen if s['place'] == place and abs(s['plot'] / e['size'] - 1) < .01), None)
        if s is None:
            seen.append(dict(place=place, plot=round(e['size']), ask=e['ask'], first_seen=today, last_seen=today))
            what = 'NEW'
        else:
            what = f"CUT from {s['ask'] / 1e6:.1f}M" if e['ask'] <= s['ask'] * .95 else ''
            s.update(ask=min(s['ask'], e['ask']), last_seen=today)
        if what and not first_run:
            against = f"{e['ask'] / e['value'] - 1:+.0%} against sales" if e['value'] else 'no like sales'
            print(what, place, e['beds'], 'bed', round(e['size']), 'sq ft', f"{e['ask'] / 1e6:.1f}M", against, e['solid'], e['status'], e['url'])
    json.dump(seen, open(path, 'w'), indent=0)
    print(len(seen), 'homes seen so far')


def tables():
    by = {i: e for e in json.load(open(os.path.join(P.OUT, 'estates.json'))) for i in e['ids']}
    ad = {re.search(r'-(\d+)\.html', x[0])[1]: x for x in P.lines('edetails_*.json') if x[1]}
    own = {x[0]: x for x in listings()}     # the picked ad itself: its group may be led by another agent's
    rows, page = [], []
    posts = json.load(open(os.path.join(P.HERE, 'posts.json')))      # what the user reads in the feed: 40 to 100 words
    no = {i for k, v in json.load(open(os.path.join(P.HERE, 'rejected.json'))).items() for i in [k, *v['other_ads']]}      # Not for me: never add back
    summaries = json.load(open(os.path.join(P.HERE, 'summaries.json')))      # the closed post: one or two sentences, 200 characters at most
    assert not (bad := [i for i, t in summaries.items() if len(t) > 200]), bad
    book = sales()
    for n, (i, why, check, fix, first) in enumerate(json.load(open(os.path.join(P.HERE, 'estate_picks.json'))), 1):
        assert not no & set(by[i]['ids']), f'{i} is a home the user turned down'
        o = own[i]
        e = {**by[i], 'beds': o[2], 'status': o[6], 'listed': o[7], 'agency': o[8], 'ask': ad[i][1], 'size': ad[i][3] or by[i]['size'], 'url': 'https://www.propertyfinder.ae' + ad[i][0].replace('https://www.propertyfinder.ae', ''), **fix}
        if e['area'] == 'Palm Jumeirah':                  # like sales are pooled over fronds, so name the frond of each
            frond = {(x[1], x[2], x[3]): m[0] for x in book['Dubai'] if (m := re.search(r'Frond \w', x[0]))}
            e['sales'] = [(d, a, size, ' '.join(t for t in (who, frond.get((d, a, size), '')) if t)) for d, a, size, who in e['sales']]
        r = dict(zip(P.COLUMNS, P.row(e, n, why, check)))
        r.update({'Plot (sq ft)': round(e['size']), 'House (sq ft)': fix.get('house') or ad[i][2] or '', 'Asking per sq ft of plot': round(e['ask'] / e['size']),
                  'Recent sales per sq ft of plot': round(e['value'] / e['size']) if e['value'] else '', 'WhatsApp': ad[i][8] or ''})
        rows.append([r[c] for c in COLUMNS])
        name = ', '.join(p for p in r['Home'].split(', ') if p != e['area']) or e['area']
        page.append(dict(id=i, name=name, area=e['area'], city=e['city'], status='Ready' if e['status'].startswith('completed') else 'Off-plan', beds=e['beds'], plot=round(e['size']),
                         house=fix.get('house') or ad[i][2] or None, ask=e['ask'], likely=r['Likely price (AED)'], open=r['Opening offer (AED)'], solid=e['solid'], first_seen=first, summary=summaries[i], post=posts[i], why=why, check=check,
                         sales=r['Latest like sales'], ad=e['url'], wa=ad[i][8] or None, agent=r['Listed by']))
    with open(os.path.join(P.OUT, 'estates.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(COLUMNS); w.writerows(rows)
    launches = [dict(id=re.sub(r'\W+', '-', r['Project'].lower()).strip('-'), name=r['Project'], area=r['Location'], city=r['City'], developer=r['Developer'], kind=r['Kind'],
                     **{'from': int(r['From (AED)']) if r['From (AED)'] else None}, due=r['Due'], plan=r['Payment plan'], first_seen=r['First seen'], on_sale=r['On sale now'],
                     paid=r['What buyers have actually paid'], view=r['What to do'], source=r['Source']) for r in csv.DictReader(open(os.path.join(P.HERE, 'launches.csv')))]
    for l in launches:
        l['summary'], l['post'] = summaries[l['id']], posts[l['id']]
    os.makedirs(os.path.dirname(PAGE), exist_ok=True)
    json.dump(dict(asof=P.TODAY.isoformat(), places=PLACES_TEXT, estates=page, launches=launches), open(PAGE, 'w'), indent=1, ensure_ascii=False)
    print(len(rows), 'estates and', len(launches), 'launches written')


def same():
    """Registered sales of the same plot size (within 0.6%) in the same place, for every pick. A plot size is nearly a fingerprint:
    it can show what this very home sold for. Read it before writing a home up."""
    word = {'Emirates Hills': 'Emirates Hills', 'Dubai Hills Estate': 'Hadaeq|Dubai Hills', 'Jumeirah': 'Pearl', 'Al Hudayriat Island': 'Hidayr', 'Saadiyat Island': 'aadiyat'}
    book = {(x[0], x[3], x[4], x[6], x[7]) for f in ('fam_*.json', 'land_*.json') for x in P.lines(f)}
    book |= {(x[1] + ' ' + x[3], x[6], x[8], x[0], f'{x[11]}, house {x[7]}') for x in P.lines('adrec_*.json') if x[8]}
    for e in json.load(open(PAGE))['estates']:
        print(e['id'], e['area'], e['name'], e['plot'], 'house', e['house'], 'asks', e['ask'])
        for s in sorted(book, key=lambda s: s[3], reverse=True):
            if re.search(word.get(e['area'], e['area']), s[0]) and abs(s[2] / e['plot'] - 1) < .006:
                print('    ', *s)


if __name__ == '__main__':
    {'tables': tables, 'new': new, 'same': same}.get(' '.join(sys.argv[1:]), main)()
