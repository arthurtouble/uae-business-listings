"""Turn the saved listing pages into {url: {'kv': {label: value}, 'desc': text}}."""
import json, re, glob, html
from collections import Counter

import os
D = os.environ.get('DATA_DIR', 'data').rstrip('/') + '/'   # the repo's data folder (was a fixed upload path)
def load(name):
    f = sorted(glob.glob(D + name))
    return json.load(open(f[-1])) if f else []

JUNK = re.compile(r'^(arrow_back|zoom_in|share|print|error|Error|Share|Post|Email|Contact seller|Show More|keyboard_arrow_down|Advertisement|'
                  r'money_bag|account_balance|account_balance_wallet|credit_score|location_city|emoji_people|business_center|check_circle|category|history|public|payments|'
                  r'\+ \d+ images|View images|View More|Search|Schedule a Tour|Similar Listings|Share on:|WhatsApp|Pinterest|Facebook|X|LinkedIn|Featured|Hot Offer)$')
LABEL_LINE = re.compile(r'^([A-Z%][A-Za-z0-9 /&()\'’.,%-]{1,48}):\s*$')
INLINE = re.compile(r'^[•\-–*]?\s*([A-Z][A-Za-z0-9 /&()\'’.%-]{1,40}?)\s*:\s+(.{1,300})$')

def lines_of(text):
    out = []
    for l in (text or '').split('\n'):
        l = l.strip()
        if not l or JUNK.match(l): continue
        out.append(l)
    return out

def kv_generic(lines):
    kv, used = {}, set()
    i = 0
    while i < len(lines):
        l = lines[i]
        m = LABEL_LINE.match(l)
        if m and i + 1 < len(lines):
            vals, j = [], i + 1
            while j < len(lines) and not LABEL_LINE.match(lines[j]) and len(vals) < 6:
                nxt = lines[j]
                if vals and not (nxt in (',',) or vals[-1].endswith(',') or nxt.startswith(',') or (len(nxt) < 30 and len(vals[-1]) < 30 and not re.search(r'[.!?]$', vals[-1]))): break
                vals.append(nxt); j += 1
            v = ' '.join(vals).replace(' , ', ', ').strip()
            if v and m.group(1) not in kv: kv[m.group(1)] = v
            used.update(range(i, j)); i = j; continue
        m = INLINE.match(l)
        if m and not re.search(r'https?:', m.group(1)):
            k = m.group(1).strip()
            if k not in kv and len(k.split()) <= 6: kv[k] = m.group(2).strip()
            used.add(i)
        i += 1
    return kv, used

def strip_html(s):
    s = re.sub(r'<br\s*/?>', '\n', s or '', flags=re.I)
    s = re.sub(r'</(p|li|div|h\d)>', '\n', s, flags=re.I)
    return html.unescape(re.sub(r'<[^>]+>', ' ', s))

def desc_between(lines, start_pat, end_pat, used):
    out, on = [], start_pat is None
    for i, l in enumerate(lines):
        if not on and start_pat and re.search(start_pat, l): on = True; continue
        if on and end_pat and re.search(end_pat, l): break
        if on and i not in used and len(l) > 25: out.append(l)
    return '\n'.join(out)

def build():
    R = {}
    # uae.businessesforsale.com
    for e in load('bfs_detail_businessesforsale_com.json'):
        L = lines_of(e['text']); kv, used = kv_generic(L)
        desc = desc_between(L, r'^(Cash Flow|Sales Revenue|Asking Price|Franchise Fee|Profile)\b', r'^(Property Information|Business Operation|Other Information|Related Businesses|Other Featured Territories)$', used)
        if not desc: desc = desc_between(L, r'^Profile$', r'^(Related|Other Featured)', used)
        R[e['u'].split('?')[0]] = {'kv': kv, 'desc': desc}
    # businessesforsale.ae
    for e in load('bfs_detail_businessesforsale_ae.json'):
        t = e['text']
        faq = t.split('Frequently Asked Questions')
        body = faq[0]
        lines = [l for l in body.split('\n')[1:]]  # first line is header strip
        kv = {}
        if len(faq) > 1:
            for q, a in re.findall(r'\n?([A-Z][^?\n]{5,90}\?)\s*([^\n]+)', faq[1]):
                kv['Q: ' + q] = a.strip()
        L = [l.lstrip('#• ').strip() for l in lines if l.strip()]
        kv2, used = kv_generic(L)
        kv.update(kv2)
        R[e['u']] = {'kv': kv, 'desc': '\n'.join(l for i, l in enumerate(L) if i not in used)}
    # aceelites
    for e in load('bfs_detail_aceelites.json'):
        L = lines_of(e['text']); kv, used = kv_generic(L)
        # "value\nLabel" overview pairs
        for i in range(1, len(L)):
            if L[i] in ('Business Type', 'Area Size', 'Bedrooms', 'Bathrooms', 'Year Built', 'Garage') and L[i] not in kv: kv[L[i]] = L[i - 1]
        desc = desc_between(L, r'^Description$', r'^(BUSINESS DETAILS|ASSETS & FEATURES|Similar Listings|Schedule a Tour|Address|Details)', used)
        R[e['u']] = {'kv': kv, 'desc': desc, 'title': e.get('title', '')}
    # uaebusinessforsale.ae
    for e in load('bfs_detail_uaebusinessforsale.json'):
        L = lines_of(e['text']); kv, used = kv_generic(L)
        R[e['u']] = {'kv': kv, 'desc': '\n'.join(l for i, l in enumerate(L) if i not in used and len(l) > 40)[:5000], 'title': e.get('title', '')}
    # tobuz
    for e in load('bfs_detail_tobuz.json'):
        L = lines_of(e['text']); kv, used = kv_generic(L)
        desc = desc_between(L, r'^Business Description$', r'^(Business Location|Business Features)$', used)
        feats = desc_between(L, r'^Business Features$', r'^(Business Category|Operational Information)$', set())
        if feats: kv['Business features'] = '; '.join(feats.split('\n'))
        R[e['u']] = {'kv': kv, 'desc': desc}
    # sellanybiz
    SECS = ['Description', 'Reason for sale', 'Products & services', 'Customers & market', 'Operations & team', 'Growth opportunities', 'Revenue and earnings by year', 'Valuation']
    for e in load('bfs_detail_sellanybiz.json'):
        t = e['text'].split('Recommended businesses for sale')[0]
        L = [l.strip() for l in t.split('\n') if l.strip()]
        secs, cur = {}, None
        for l in L:
            if l in SECS: cur = l; secs[cur] = []; continue
            if cur: secs[cur].append(l)
        kv = {}
        if 'Reason for sale' in secs: kv['Reason for sale'] = ' '.join(secs['Reason for sale'])
        fy = re.findall(r'\n(FY20\d\d)\n(?:(Part year[^\n]*)\n)?(AED [\d,]+|—)\n(AED [\d,]+|—)', t)
        full = [f for f in fy if not f[1]]
        if full:
            y, _, rv, eb = full[-1]
            kv['FY revenue'] = rv; kv['FY EBITDA'] = eb; kv['FY year'] = y
        if fy: kv['Financials by year'] = '; '.join(f"{a}{' (part)' if b else ''}: revenue {c}, EBITDA {d}" for a, b, c, d in fy)
        m = re.search(r'\n(\d+) people\n', t)
        if m: kv['Employees'] = m.group(1)
        m = re.search(r'\nEst\. (\d{4})\n', t)
        if m: kv['Year established'] = m.group(1)
        m = re.search(r'\n(\d+)\nExit readiness\n', t)
        if m: kv['Exit readiness score (/100)'] = m.group(1)
        desc = ' '.join(secs.get('Description', []))
        more = []
        for k in ('Products & services', 'Customers & market', 'Operations & team'):
            if secs.get(k): more.append(' '.join(secs[k]))
        if secs.get('Growth opportunities'): kv['Growth opportunities'] = '; '.join(secs['Growth opportunities'][:8])
        R[e['u']] = {'kv': kv, 'desc': desc, 'more': ' '.join(more)}
    # bizquartz (structured fields)
    for e in load('bfs_detail_bizquartz.json'):
        f = e.get('fields', {})
        R[e['u']] = {'kv': {}, 'fields': f, 'desc': strip_html(f.get('summary', '')).strip()}
    # dubizzle
    for e in load('bfs_detail_dubizzle.json'):
        if e.get('err'): continue
        d = strip_html(e.get('desc', ''))
        L = [l.strip() for l in d.split('\n') if l.strip()]
        kv, used = kv_generic(L)
        R[e['u']] = {'kv': kv, 'desc': d.strip(), 'posted': e.get('posted'), 'loc': e.get('loc', ''), 'kv_from_desc': True}
    # smergers
    for e in load('bfs_detail_smergers.json'):
        e['text'] = re.sub(r'\n(AED|USD|INR|\$)\n', r'\n\1 ', e['text'])
        e['text'] = re.sub(r'\n(\d[\d.,]*\s*(?:thousand|million|billion|K|M|Cr|Lakh)?)\n', lambda m: '\n' + m.group(1) + '\n', e['text'])
        e['text'] = re.sub(r'(Includes physical assets worth)\n', r'\1 ', e['text'])
        e['text'] = re.sub(r'\n(\d[\d.]*)\n/ 10', r'\n\1/10', e['text'])
        L = lines_of(e['text']); kv, used = kv_generic(L)
        # "Label\nValue" overview block (no colons)
        for lab in ('Established', 'Employees', 'Legal Entity', 'Reported Sales', 'Run Rate Sales', 'EBITDA Margin', 'Industries', 'Locations', 'Listed By', 'Status', 'Overall Rating'):
            if lab in L:
                i = L.index(lab)
                if i + 1 < len(L): kv.setdefault(lab, L[i + 1])
        m = re.search(r'Asking Price:\s*([^\n(]+)', e['text'])
        if m: kv.setdefault('Asking Price', m.group(1).strip())
        m = re.search(r'Includes physical assets worth ([^\n]+)', e['text'])
        if m: kv['Physical assets'] = m.group(1).strip()
        m = re.search(r'Reason:\s*([^\n]+)', e['text'])
        if m: kv['Reason for sale'] = m.group(1).replace('... View More', '…').strip()
        secs = {}
        for name in ('Business Overview', 'Products & Services Overview', 'Assets Overview', 'Facilities Overview', 'Capitalization Overview'):
            m = re.search(re.escape(name) + r'\n(.*?)(?=\n(?:Business Overview|Products & Services Overview|Assets Overview|Facilities Overview|Capitalization Overview|Tags:|View images)\b|$)', e['text'], re.S)
            if m: secs[name] = m.group(1).strip()
        if 'Established' in kv and not re.search(r'(19|20)\d\d', kv['Established']): kv['Years trading'] = kv.pop('Established')
        kv.pop('Asking Price:', None)
        R[e['u']] = {'kv': kv, 'desc': secs.get('Business Overview', ''), 'sections': secs}
    # bxb
    for e in load('bfs_enrich_bxb.json'):
        kv = {k: v for k, v in e.items() if k not in ('u', 'ref') and v and not str(v).startswith('Subscribe')}
        R[e['u']] = {'kv': kv, 'desc': kv.pop('products and services', '')}
    return R

if __name__ == '__main__':
    R = build()
    c = Counter()
    for v in R.values():
        for k in v['kv']: c[k.lower()] += 1
    print(len(R))
    for k, n in c.most_common(120): print(n, k)
