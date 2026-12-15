"""Weekly fetch of UAE business-for-sale listings (no browser).

Writes the same raw files the cleaner expects into DATA_DIR:
  bfs_scrape_<n>_<site>.json   (search-page rows)
  bfs_detail_<site>.json       (listing-page text / fields)
Listing pages already fetched in an earlier run are reused from the snapshot,
so only new listings are opened each week.

Usage: python fetch.py DATA_DIR [--sites a,b,c]
"""
import json, os, re, sys, time, random, html
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

DATA = Path(sys.argv[1] if len(sys.argv) > 1 else 'data')
ONLY = None
for a in sys.argv:
    if a.startswith('--sites='): ONLY = set(a.split('=', 1)[1].split(','))
S = requests.Session()
S.headers.update({'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36',
                  'Accept-Language': 'en-US,en;q=0.9'})
PERSONAL = re.compile(r'(@[a-z0-9.-]+\.[a-z]{2,})|(\+\d[\d\s-]{8,}\d)|(\b0\d{8,9}\b)', re.I)
LOG = []

# Sites that block the cloud are read in the Claude desktop app's browser (browser/harvest.js).
# With HARVEST_DIR set, their pages come from the harvest_*.json files saved there, and any page
# of theirs that is missing is listed in DATA/needed_urls.json for the next browser pass.
BROWSER_HOSTS = ('uae.businessesforsale.com', 'dubizzle.com', 'app.bxb.ae', 'aceelites.com')
HARVEST, NEEDED, IN_DETAILS = {}, [], [False]
if os.environ.get('HARVEST_DIR'):
    import glob as _g
    for _f in sorted(_g.glob(os.path.join(os.environ['HARVEST_DIR'], 'harvest_*.json'))):
        try: HARVEST.update(json.load(open(_f)))
        except Exception: pass

class _Page:
    def __init__(self, url, text): self.url, self.text, self.status_code = url, text, 200
    def json(self): return json.loads(self.text)

def _browser_site(url): return any(h in url.split('/')[2] for h in BROWSER_HOSTS)

def get(url, tries=6, pause=0.4):
    if _browser_site(url):
        if url in HARVEST: return _Page(url, HARVEST[url])
        if IN_DETAILS[0] or url.endswith('.xml'): NEEDED.append(url)
        return None
    for t in range(tries):
        try:
            r = S.get(url, timeout=30)
            if r.status_code in (429, 503):
                time.sleep(6 * (t + 1)); continue
            time.sleep(pause)
            return r
        except requests.RequestException:
            time.sleep(3 * (t + 1))
    return None

def soup(r): return BeautifulSoup(r.text, 'html.parser')

def raw_text(sp, root=None):
    for t in sp(['script', 'style', 'noscript', 'svg', 'header', 'footer', 'nav', 'iframe', 'form']): t.decompose()
    node = root or sp.find('main') or sp.body or sp
    lines = [re.sub(r'[ \t ]+', ' ', s).strip() for s in node.get_text('\n').split('\n')]
    return PERSONAL.sub('[removed]', '\n'.join(l for l in lines if l))[:12000]

def save(name, obj):
    if not obj:  # a site that blocked us or changed its pages: keep last week's file rather than wiping it
        LOG.append(f'{name}: nothing came back, kept the previous file'); return
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False))
    if name.startswith('bfs_scrape_') and obj:  # record which search lists were refreshed, and when
        f = DATA / 'refreshed.json'
        d = json.loads(f.read_text()) if f.exists() else {}
        d[name] = time.strftime('%Y-%m-%d'); f.write_text(json.dumps(d, indent=1))

def load(name):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else []

def details(site, urls, fn, conc_pause=0.5):
    """Fetch listing pages not already in the snapshot. fn(url, response) -> dict or None."""
    old = {e['u']: e for e in load(f'bfs_detail_{site}.json')}
    out, new = [], 0
    IN_DETAILS[0] = True
    for u in urls:
        if u in old and (old[u].get('text') or old[u].get('fields') or old[u].get('desc') or len(old[u]) > 4):
            out.append(old[u]); continue
        r = get(u, pause=conc_pause)
        if r is None or r.status_code != 200:
            if not _browser_site(u): LOG.append(f'{site}: detail {getattr(r, "status_code", "x")} {u}')
            continue
        try:
            e = fn(u, r)
            if e: out.append(e); new += 1
        except Exception as ex:
            LOG.append(f'{site}: parse error {u} {ex}')
    IN_DETAILS[0] = False
    save(f'bfs_detail_{site}.json', out)
    LOG.append(f'{site}: {len(urls)} listings, {new} new listing pages read')

# ---------------------------------------------------------------- sites
def site_bfs_ae():
    rows, seen = [], set()
    for p in range(1, 40):
        r = get(f'https://businessesforsale.ae/properties?191c55a6_page={p}')
        if not r or r.status_code != 200: break
        added = 0
        for a in soup(r).select('a.property-card'):
            f = lambda k: (a.select_one(f'[fs-list-field="{k}"]').get_text(strip=True) if a.select_one(f'[fs-list-field="{k}"]') else '')
            u = urljoin('https://businessesforsale.ae', a.get('href'))
            if u in seen: continue
            seen.add(u); added += 1
            rows.append({'ref': f('ref'), 'name': f('name'), 'location': f('location'), 'price': f('price'), 'pricenum': f('pricenum'),
                         'sector': f('sector'), 'category': f('category'), 'url': u})
        if not added: break
    save('bfs_scrape_0_businessesforsale_ae.json', rows)
    def fn(u, r):
        sp = soup(r); pieces = []
        hd = sp.select_one('.property-header-info')
        if hd: pieces.append(hd.get_text(' ', strip=True))
        rt = sp.select_one('.w-richtext')
        if rt:
            for n in rt.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li']):
                t = n.get_text(' ', strip=True)
                if t: pieces.append(('## ' if n.name.startswith('h') else '• ' if n.name == 'li' else '') + t)
        return {'u': u, 'title': sp.title.get_text(strip=True) if sp.title else '', 'text': PERSONAL.sub('[removed]', '\n'.join(pieces))[:14000]}
    details('businessesforsale_ae', [x['url'] for x in rows], fn, 0.2)

def site_bfs_com():
    rows, seen = [], set()
    for p in range(1, 60):
        u = 'https://uae.businessesforsale.com/emirates/search' + ('' if p == 1 else f'/businesses-for-sale-{p}')
        r = get(u)
        if not r or r.status_code != 200: break
        added = 0
        for c in soup(r).select('.result-table'):
            a = c.select_one('.result-header h2 a')
            if not a: continue
            href = a.get('href')
            if href in seen: continue
            seen.add(href); added += 1
            facts = {}
            for f in c.select('.financial-fact'):
                dt, dd = f.select_one('dt'), f.select_one('dd')
                if dt and dd: facts[dt.get_text(strip=True).rstrip(':')] = dd.get_text(strip=True)
            loc = c.select_one('.t-loc .result-cell')
            d = c.select_one('.result-middle-description p')
            rows.append({'t': a.get_text(strip=True), 'u': href, 'loc': loc.get_text(strip=True) if loc else '', 'f': facts,
                         'd': d.get_text(' ', strip=True).replace('More details »', '').strip() if d else ''})
        if not added: break
    save('bfs_scrape_1_businessesforsale.json', rows)
    urls = list(dict.fromkeys(x['u'] for x in rows))
    details('businessesforsale_com', urls, lambda u, r: {'u': u, 'text': raw_text(soup(r))}, 0.3)

def _next_data(txt):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', txt, re.S)
    return json.loads(m.group(1)) if m else None

def _find(o, pred, d=0):
    if d > 12 or not isinstance(o, (dict, list)): return None
    if pred(o): return o
    for v in (o.values() if isinstance(o, dict) else o):
        f = _find(v, pred, d + 1)
        if f is not None: return f
    return None

def site_dubizzle():
    rows, seen = [], set()
    for p in range(1, 40):
        r = get(f'https://uae.dubizzle.com/classified/business-industrial/businesses-for-sale/?page={p}')
        if not r or r.status_code != 200: LOG.append(f'dubizzle: list status {getattr(r, "status_code", "x")}'); break
        nd = _next_data(r.text)
        hits = _find(nd, lambda o: isinstance(o, list) and o and isinstance(o[0], dict) and 'absolute_url' in o[0] and 'details' in o[0]) or []
        added = 0
        for x in hits:
            if x['id'] in seen: continue
            seen.add(x['id']); added += 1
            nm = x.get('name')
            rows.append({'t': nm.get('en') if isinstance(nm, dict) else nm, 'price': x.get('price'),
                         'loc': ', '.join(reversed((x.get('location_list') or {}).get('en', [])[1:])),
                         'cat': ((x.get('category') or {}).get('en') or [None] * 3)[2], 'u': (x.get('absolute_url') or {}).get('en'),
                         'date': time.strftime('%Y-%m-%d', time.gmtime(x.get('added', 0)))})
        if not added: break
    save('bfs_scrape_2_dubizzle.json', rows)
    def fn(u, r):
        nd = _next_data(r.text)
        f = _find(nd, lambda o: isinstance(o, dict) and o.get('description') and (o.get('uuid') or o.get('object_id')) and 'details' in o)
        if not f: return None
        loc = f.get('location')
        return {'u': u, 'desc': PERSONAL.sub('[removed]', str(f.get('description') or ''))[:6000], 'posted': f.get('posted_timestamp') or '',
                'loc': json.dumps(loc)[:300] if isinstance(loc, dict) else loc}
    details('dubizzle', [x['u'] for x in rows if x['u']], fn, 0.4)

def site_bxb():
    # Search results are rendered in the browser; the sitemap lists listing pages.
    r = get('https://app.bxb.ae/sitemap.xml')
    urls = []
    if r is not None and r.status_code == 200:
        locs = re.findall(r'<loc>([^<]+)</loc>', r.text)
        for l in locs:
            if l.endswith('.xml'):
                rr = get(l)
                if rr is not None and rr.status_code == 200: urls += re.findall(r'<loc>(https://app\.bxb\.ae/sale/listing/[^<]+)</loc>', rr.text)
            elif '/sale/listing/' in l: urls.append(l)
    urls = list(dict.fromkeys(urls))
    if not urls:
        LOG.append('bxb: no sitemap listing links found; keeping last week\'s bxb data'); return
    LABELS = ['asking price', 'for', '% of shares for sale', 'business sale type', 'emirate', 'area', 'sector & subsector', 'year established',
              'number of employees', 'reason for sale', 'business attributes', 'products and services', 'business overview', 'company gallery', 'disclaimer']
    def fn(u, r):
        sp = soup(r); lines = raw_text(sp).split('\n'); o = {'u': u}; cur = None
        for S_ in lines:
            l = S_.lower()
            if l in LABELS or re.match(r'^annual (revenue|profit|net profit|ebitda)', l): cur = l; o[cur] = []; continue
            if l.startswith('copyright'): cur = None
            if cur and cur not in ('disclaimer', 'company gallery'): o[cur].append(S_)
        for k in list(o):
            if isinstance(o[k], list): o[k] = ' '.join(o[k])[:700]
        m = re.search(r'Listing ID:\s*(\S+)', '\n'.join(lines)); o['ref'] = m.group(1) if m else ''
        h1 = sp.find('h1'); o['title'] = h1.get_text(strip=True) if h1 else ''
        return o
    details('bxb_pages', urls, fn, 0.4)
    en = load('bfs_detail_bxb_pages.json')
    save('bfs_enrich_bxb.json', en)
    save('bfs_scrape_3_bxb.json', [{'t': e.get('title') or e['u'].rstrip('/').split('/')[-1], 'price': e.get('asking price', ''), 'u': e['u'], 'tags': ''} for e in en])

def site_tobuz():
    rows, seen = [], set()
    for p in range(1, 150):
        r = get(f'https://tobuz.com/-for-sale-dubai/business/{p}', pause=0.3)
        if not r or r.status_code != 200: break
        added = 0
        for c in soup(r).select('.pd10'):
            a = c.select_one('.alt a')
            m = re.search(r"contact_business2\((\d+),'([^']+)','(\w+)'", (a.get('onclick') if a else '') or '')
            if not m or m.group(1) in seen: continue
            seen.add(m.group(1)); added += 1
            g = lambda s: c.select_one(s).get_text(' ', strip=True) if c.select_one(s) else ''
            rows.append({'t': (a.get('title') or '').strip(), 'cat': g('.title a'), 'price': g('.price'), 'loc': g('.location'), 'id': m.group(1),
                         'u': f'https://tobuz.com/{m.group(3).lower()}/{m.group(2)}/L-{m.group(1)}'})
        if not added: break
    save('bfs_scrape_4_tobuz.json', rows)
    details('tobuz', [x['u'] for x in rows], lambda u, r: {'u': u, 'text': raw_text(soup(r))}, 0.3)

def site_uaebfs():
    r = get('https://www.uaebusinessforsale.ae/businesses-for-sale')
    rows = []
    if r is not None and r.status_code == 200:
        for li in soup(r).select('li.group'):
            if 'Asking price' not in li.get_text(): continue
            lines = [l.strip() for l in li.get_text('\n').split('\n') if l.strip() and l.strip() not in ('·', 'Show more')]
            h = li.find(['h2', 'h3']); t = h.get_text(strip=True) if h else ''
            ip = lines.index('Asking price') if 'Asking price' in lines else -1
            ir = next((i for i, s in enumerate(lines) if 'revenue' in s.lower()), -1)
            a = li.find('a', href=True)
            rows.append({'t': t, 'loc': lines[0], 'desc': lines[lines.index(t) + 1] if t in lines and lines.index(t) + 1 < len(lines) else '',
                         'price': lines[ip + 1] if ip >= 0 else '', 'rev': lines[ir + 1] if ir >= 0 else '', 'u': urljoin(r.url, a['href']) if a else ''})
    save('bfs_scrape_5_uaebusinessforsale.json', rows)
    details('uaebusinessforsale', [x['u'] for x in rows if x['u']], lambda u, r: {'u': u, 'title': '', 'text': raw_text(soup(r))}, 0.3)

def site_aceelites():
    out = {}
    for p in range(1, 30):
        r = get('https://aceelites.com/city/dubai/' + ('' if p == 1 else f'page/{p}/'))
        if not r or r.status_code != 200: break
        items = soup(r).select('.item-wrap')
        if not items: break
        for c in items:
            a = c.select_one('.item-title a') or c.select_one('h2 a')
            if not a: continue
            txt = re.sub(r'\s+', ' ', c.get_text(' '))
            ty = c.select_one('[class*=type]'); ad = c.select_one('address, .item-address')
            out[a['href']] = {'t': a.get_text(strip=True), 'u': a['href'], 'price': (re.search(r'AED\s?[\d,]+', txt) or [''])[0],
                              'cat': ty.get_text(strip=True) if ty else '', 'loc': ad.get_text(strip=True) if ad else '',
                              'size': (re.search(r'([\d,]+)\s*sqft', txt, re.I) or ['', ''])[1]}
    rows = list(out.values())
    save('bfs_scrape_6_aceelites_v2.json', rows)
    def fn(u, r):
        sp = soup(r)
        for s in sp.select('.property-contact-agent-wrap, #property-contact-agent-wrap, .agent-detail, .similar-property-wrap, .sidebar, aside'): s.decompose()
        h1 = sp.find('h1')
        return {'u': u, 'title': h1.get_text(strip=True) if h1 else '', 'text': raw_text(sp, sp.select_one('.property-view, .property-detail-wrap, main, #main-wrap'))}
    details('aceelites', [x['u'] for x in rows], fn, 0.3)

def site_smergers():
    base = 'https://www.smergers.com/businesses-for-sale-and-investment-in-uae/c470b/'
    rows, seen, empty = [], set(), 0
    T = lambda e: re.sub(r'\s+', ' ', e.get_text(' ')).strip() if e else ''
    for p in range(1, 160):
        r = get(base + f'?page={p}', pause=1.2)
        if not r or r.status_code != 200: break
        items = soup(r).select('.listing-item'); added = 0
        for c in items:
            a = c.select_one('h2 a')
            if not a: continue
            u = urljoin('https://www.smergers.com', a['href'])
            if u in seen: continue
            seen.add(u); added += 1
            m = {}; cols = c.select('.bg-grey-100 > div[class*=col-xs-6]')
            for i in range(0, len(cols) - 1, 2): m[T(cols[i])] = T(cols[i + 1])
            sm = c.select_one('.listing-contact-button .sme-v3-smalltext')
            bold = c.select_one('.listing-contact-button .sme-v3-bolder')
            rows.append({'t': (a.get('title') or T(a)).strip(), 'u': u, 'short': T(c.select_one('[itemprop=name]')), 'loc': T(c.select_one('.location')),
                         'sales': m.get('Run Rate Sales', ''), 'ebitda': m.get('EBITDA Margin', ''),
                         'deal': sm.contents[0].strip() if sm and sm.contents and isinstance(sm.contents[0], str) else '',
                         'dealval': (bold.get('data-title') or '').strip() if bold else ''})
        if not added:
            empty += 1
            if empty >= 2: break
        else: empty = 0
    save('bfs_scrape_7_smergers.json', rows)
    def fn(u, r):
        sp = soup(r)
        t = raw_text(sp)
        cut = t.find('Disclaimer: SMERGERS')
        return {'u': u, 'title': sp.title.get_text(strip=True) if sp.title else '', 'text': t[:cut] if cut > 0 else t}
    details('smergers', [x['u'] for x in rows], fn, 1.0)

def site_bizquartz():
    r = get('https://www.bizquartz.com/sitemap.xml')
    if r is None or r.status_code != 200: LOG.append('bizquartz: sitemap failed'); return
    urls = list(dict.fromkeys(re.findall(r'<loc>(https://www\.bizquartz\.com/business-for-sale/\d+/[^<]+)</loc>', r.text)))
    SKIP = re.compile(r'mobile|email|phone|contact|broker|advertiser|whatsapp|gallery|image|user|ldeposit|totalnopayment|pmode|ccode[2-9]', re.I)
    def fn(u, r):
        m = re.search(r'<script data-page="app" type="application/json">(.*?)</script>', r.text, re.S)
        if not m: return None
        L = json.loads(html.unescape(m.group(1)) if m.group(1).startswith('{&') else m.group(1))['props'].get('listing')
        if not L: return None
        c = {k: (PERSONAL.sub('[removed]', v)[:5000] if isinstance(v, str) else v) for k, v in L.items()
             if not SKIP.search(k) and v not in (None, '') and not isinstance(v, (dict, list))}
        return {'u': u, 'fields': c}
    details('bizquartz', urls, fn, 0.15)
    det = load('bfs_detail_bizquartz.json')
    save('bfs_scrape_8_bizquartz.json', [{'ref': e['fields'].get('listing_id'), 't': e['fields'].get('title'), 'sector': e['fields'].get('sector'),
        'sub': e['fields'].get('subsector'), 'loc': e['fields'].get('location'), 'city': e['fields'].get('city'), 'price': e['fields'].get('asking_price'),
        'cur': e['fields'].get('ccode1'), 'rent': e['fields'].get('rent'), 'turnover': e['fields'].get('turnover'), 'profit': e['fields'].get('profit'),
        'size': e['fields'].get('shop_size'), 'unit': e['fields'].get('shop_unit'), 'desc': e['fields'].get('mdescription'),
        'status': e['fields'].get('istatus'), 'created': e['fields'].get('created_at'), 'u': e['u']} for e in det])

def site_sellanybiz():
    urls = []
    for p in range(1, 20):
        r = get('https://sellanybiz.com/listings/ae' + ('' if p == 1 else f'/page/{p}'))
        if not r or r.status_code != 200: break
        added = 0
        for s in soup(r).select('script[type="application/ld+json"]'):
            try: j = json.loads(s.string or '')
            except Exception: continue
            if isinstance(j, dict) and j.get('@type') == 'ItemList':
                for e in j['itemListElement']:
                    if e['url'] not in urls: urls.append(e['url']); added += 1
        if not added: break
    def fn(u, r):
        sp = soup(r)
        ld = '\n'.join(s.string or '' for s in sp.select('script[type="application/ld+json"]') if '"Product"' in (s.string or ''))
        return {'u': u, 'title': sp.title.get_text(strip=True) if sp.title else '', 'ld': PERSONAL.sub('[removed]', ld)[:8000], 'text': raw_text(sp)}
    details('sellanybiz', urls, fn, 0.3)
    rows = []
    for e in load('bfs_detail_sellanybiz.json'):
        t = e['text']; L = t.split('\n')
        prod = {}
        try: prod = json.loads(e['ld'].split('\n')[0]) if e.get('ld') else {}
        except Exception: pass
        price = (prod.get('offers') or {}).get('price')
        g = lambda k: (L[L.index(k) + 1] + ' ' + L[L.index(k) + 2]) if k in L and L.index(k) + 2 < len(L) else ''
        rows.append({'t': prod.get('name') or e['title'], 'u': e['u'], 'sector': prod.get('category', ''), 'loc': '',
                     'price': f'AED {price}' if price else '', 'rev': g('Revenue'), 'profit': g('Profit'),
                     'est': (re.search(r'\nEst\. (\d{4})\n', t) or ['', ''])[1], 'staff': (re.search(r'\n(\d+ people)\n', t) or ['', ''])[1]})
    save('bfs_scrape_9_sellanybiz_v2.json', rows)

def site_se2invest():
    # se2invest renders in the browser from its public listing feed; read that feed.
    rows, page = [], 1
    while page < 30:
        for wait in (0, 30, 60, 120):  # the feed answers 403 for a while after a few quick pages: wait and ask again
            time.sleep(wait)
            r = get(f'https://app.se2invest.ae/business-listing?page={page}', pause=3)
            if r is not None and r.status_code != 403: break
        if r is None or r.status_code != 200: LOG.append(f'se2invest: stopped at page {page}'); break
        try: j = r.json()
        except ValueError: break
        items = j.get('data') if isinstance(j, dict) else j
        if isinstance(items, dict): items = items.get('data') or items.get('items')
        if not items: break
        for x in items:
            rows.append({'t': x.get('name'), 'u': f"https://se2invest.ae/business/{x.get('id')}/{str(x.get('name', '')).strip().lower().replace(' ', '-')}",
                         'price': x.get('askingPrice'), 'loc': x.get('location') or x.get('city') or '', 'rev': x.get('annualRevenue') or x.get('revenue'),
                         'staff': x.get('staffNumber') or x.get('employees') or x.get('staff'), 'listed': x.get('createdAt'), 'sold': x.get('soldOut'), 'id': x.get('id'), 'raw': {k: v for k, v in x.items() if not isinstance(v, (dict, list)) and not re.search(r'phone|email|mobile|user|contact', k, re.I)}})
        page += 1
        if isinstance(j, dict) and j.get('last_page') and page > j['last_page']: break
    if rows: save('bfs_scrape_10_se2invest.json', rows)
    else: LOG.append('se2invest: listing feed unavailable this week')

SITES = {'bfs_ae': site_bfs_ae, 'bfs_com': site_bfs_com, 'dubizzle': site_dubizzle, 'bxb': site_bxb, 'tobuz': site_tobuz, 'uaebfs': site_uaebfs,
         'aceelites': site_aceelites, 'smergers': site_smergers, 'bizquartz': site_bizquartz, 'sellanybiz': site_sellanybiz, 'se2invest': site_se2invest}

if __name__ == '__main__':
    DATA.mkdir(parents=True, exist_ok=True)
    for k, f in SITES.items():
        if ONLY and k not in ONLY: continue
        if k in ('bfs_com', 'dubizzle', 'bxb', 'aceelites') and not HARVEST and not ONLY:
            continue  # read in the desktop app's browser instead (browser/collect.js + scraper/browser_merge.py)
        t0 = time.time()
        try: f()
        except Exception as ex: LOG.append(f'{k}: FAILED {type(ex).__name__}: {ex}')
        LOG.append(f'{k}: {time.time() - t0:.0f}s')
        print(LOG[-1], flush=True)
    (DATA / 'fetch_log.txt').write_text('\n'.join(LOG))
    need = {}
    for u in dict.fromkeys(NEEDED): need.setdefault('/'.join(u.split('/')[:3]), []).append(u)
    (DATA / 'needed_urls.json').write_text(json.dumps(need, indent=1))
    print('\n'.join(LOG))
