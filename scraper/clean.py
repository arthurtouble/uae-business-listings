import json, csv, re, glob, sys, html, unicodedata
from datetime import datetime
from collections import defaultdict, Counter
from rapidfuzz import fuzz

import os
D = os.environ.get('DATA_DIR', '/mnt/user-data/uploads/Downloads').rstrip('/') + '/'
OUT_DIR = os.environ.get('OUT_DIR', '/home/claude').rstrip('/') + '/'
AI_DIR = os.environ.get('AI_DIR', '/home/claude/ai').rstrip('/') + '/'
STATE = os.environ.get('STATE_FILE', '')
USD = 3.6725  # AED is pegged to USD

def load(name):
    f = sorted(glob.glob(D + name))
    return json.load(open(f[-1])) if f else []

# ---------------- helpers ----------------
def clean_text(s, keep_nl=False):
    if not s: return ''
    s = html.unescape(re.sub(r'<[^>]+>', ' ', str(s)))
    s = ''.join(ch for ch in s if unicodedata.category(ch)[0] != 'S' or ch in '&%+$€£')  # drop emoji / symbols
    s = s.replace('‍', '').replace('️', '')
    if keep_nl:
        return '\n'.join(re.sub(r'[ \t]+', ' ', l).strip(' -|•*_') for l in s.split('\n') if l.strip(' -|•*_\t'))
    return re.sub(r'\s+', ' ', s).strip(' -|•*_')

SMALL = {'a', 'an', 'and', 'or', 'the', 'of', 'in', 'on', 'at', 'for', 'to', 'with', 'by', 'from'}
KEEP_UPPER = {'UAE', 'DIFC', 'JLT', 'JVC', 'JBR', 'DIP', 'DSO', 'RAK', 'UAQ', 'LLC', 'FZE', 'FZCO', 'IT', 'F&B', 'DHA', 'DED', 'RTA', 'KHDA', 'ADEK', 'MEP', 'SPA', 'CEO', 'PRO', 'TV', 'AED', 'USD', 'B2B', 'B2C', 'DTC', 'SAAS', 'AI', 'ROI', 'EBITDA', 'JAFZA', 'KIZAD', 'IFZA', 'DMCC', 'SAIF', 'HVAC', 'CNC', 'MOH', 'DOH', 'GCC'}
def clean_title(s):
    s = clean_text(s)
    s = re.sub(r'\s*\|\s*(Bizquartz|Tobuz|dubizzle)$', '', s, flags=re.I)
    s = re.sub(r'^(business for sale|for sale|urgent sale|urgent)\s*[-:|–]*\s*', '', s, flags=re.I)
    s = re.sub(r'(?<=[a-z])\s*[-–|]?\s*business(es)? for sale\s*$', '', s, flags=re.I).strip(' -–|,')
    s = re.sub(r'\s*[!]{2,}', '!', s).strip(' !')
    letters = [c for c in s if c.isalpha()]
    if letters and (sum(c.isupper() for c in letters) / len(letters) > 0.7 or sum(c.islower() for c in letters) / len(letters) > 0.97):
        words = []
        for i, w in enumerate(s.split(' ')):
            core = re.sub(r'[^A-Za-z&]', '', w).upper()
            if core in KEEP_UPPER: words.append(w.upper())
            elif i and w.lower() in SMALL: words.append(w.lower())
            else: words.append(w[:1].upper() + w[1:].lower())
        s = ' '.join(words)
    return s

def money(s, ctx=''):
    """Return (aed_int or None, note)."""
    if s is None or s == '': return None, ''
    if isinstance(s, (int, float)): return (int(s) if s >= 1000 else None), ''
    s = str(s).strip()
    if re.search(r'to under|request|not disclosed|undisclosed|^nil$|^—$|^-$|^n/?a$', s, re.I): return None, ''
    cur = 'AED'
    if re.search(r'\$|USD', s): cur = 'USD'
    elif re.search(r'€|EUR', s): cur = 'EUR'
    elif re.search(r'£|GBP', s): cur = 'GBP'
    elif re.search(r'₹|INR|Rs\.?', s): cur = 'INR'
    m = re.search(r'(\d[\d,]*\.?\d*)\s*(million|mn|mil|m|k|thousand|lakh|lac|crore|cr|b|bn|billion)?\b', s.replace('AED', ' ').replace('USD', ' '), re.I)
    if not m: return None, ''
    v = float(m.group(1).replace(',', ''))
    u = (m.group(2) or '').lower()
    v *= {'million': 1e6, 'mn': 1e6, 'mil': 1e6, 'm': 1e6, 'k': 1e3, 'thousand': 1e3, 'b': 1e9, 'bn': 1e9, 'billion': 1e9, 'lakh': 1e5, 'lac': 1e5, 'crore': 1e7, 'cr': 1e7}.get(u, 1)
    if cur == 'USD': return (int(v * USD) if v * USD >= 1000 else None), f'{ctx} converted from USD at 3.6725'.strip()
    if cur != 'AED': return None, f'{ctx} given in {cur}: {s}'.strip()
    return (int(v) if v >= 1000 else None), ''

def parse_date(s):
    s = (s or '').strip()
    for fmt in ('%Y-%m-%d', '%b %d, %Y', '%d %b %Y %H:%M', '%d %b %Y'):
        try: return datetime.strptime(s, fmt).date().isoformat()
        except ValueError: pass
    return ''

EMIRATES = [('Abu Dhabi', r'abu ?dhabi|al ain|mussafah|musaffah|khalifa city|reem island|yas island|saadiyat|kizad|mohammed bin zayed|mbz city|al reem'),
            ('Sharjah', r'sharjah|muwaileh|al majaz|al nahda,? sharjah|al khan|rolla|hamriyah|saif zone|al qasimia|al taawun|abu shagara|maysaloon'),
            ('Ajman', r'ajman|al jurf|al nuaimiya|al rashidiya|al mowaihat'),
            ('Umm Al Quwain', r'umm al ?quwain|\buaq\b'),
            ('Ras Al Khaimah', r'ras al ?khaimah|\brak\b|al hamra|al marjan'),
            ('Fujairah', r'fujairah|dibba|khor fakkan'),
            ('Dubai', r'dubai|business bay|\bjlt\b|jumeirah|marina|al quoz|deira|bur dubai|karama|\bdifc\b|downtown|\bjvc\b|al barsha|motor city|silicon oasis|\bdso\b|mirdif|qusais|jebel ali|\bjafza\b|\bdip\b|investment park|arjan|meydan|international city|garhoud|palm|\bjbr\b|media city|production city|sports city|al wasl|umm suqeim|liwan|damac hills|al jaddaf|ras al khor|satwa|oud metha|barsha heights|tecom|dubai hills|discovery gardens|al furjan|dubai south|al nahda|muhaisnah|rashidiya|al sufouh|city walk|al khail|dubailand|al mizhar|nad al hamar|al warqa|al rigga|naif|al muraqqabat|al twar|hor al anz|al mamzar|umm ramool|al safa|al manara|azizi riviera|la mer|dubai creek|festival city|al habtoor|bluewaters|emaar|al rasheed|port saeed|al khawaneej|al awir|warsan|lusaily|dubai outlet')]
EXPLICIT = [('Abu Dhabi', r'abu ?dhabi|al ain'), ('Sharjah', r'sharjah'), ('Ajman', r'ajman'), ('Umm Al Quwain', r'umm al ?quwain|\buaq\b'),
            ('Ras Al Khaimah', r'ras al ?khaimah|\brak\b'), ('Fujairah', r'fujairah'), ('Dubai', r'dubai(?! investment| silicon| marina| media| production| sports| hills| south| creek| outlet| mall| festival| design)|dubai\b')]
def emirate_of(*texts):
    for txt in texts:
        t = (txt or '').lower()
        hits = sorted((m.start(), name) for name, pat in EXPLICIT for m in [re.search(pat, t)] if m)
        if hits: return hits[0][1]
    for txt in texts:
        t = (txt or '').lower()
        hits = sorted((m.start(), name) for name, pat in EMIRATES for m in [re.search(pat, t)] if m)
        if hits: return hits[0][1]
    return ''

NON_UAE = r'\b(india|pakistan|saudi|ksa|riyadh|jeddah|qatar|doha|oman|muscat|bahrain|kuwait|egypt|cairo|uk\b|united kingdom|london|usa\b|united states|canada|germany|turkey|istanbul|spain|italy|france|georgia|tbilisi|cyprus|malaysia|thailand|indonesia|philippines|sri lanka|nepal|bangladesh|kenya|nigeria|south africa|lebanon|jordan)\b'

# sector taxonomy: (name, pattern) checked in order
SECTORS = [
    ('Hotels & Hospitality', r'\bhotels?\b|hotel apartment|serviced apartment|resort\b|holiday home|labou?r (camp|accommodation)|staff accommodation|hostel|motel'),
    ('Real Estate & Property', r'residential (building|tower)|commercial building|\bbuilding for sale|\btower\b(?!.*hotel)|\bland\b|plot|real estate (investment|&)|mixed[- ]use'),
    ('Healthcare & Pharma', r'clinic|medical|dental|dentist|pharmac|polyclinic|hospital|home ?care|home health|laborator|\blab\b|optical|optician|physio|rehab|diagnostic|healthcare|nursing|veterinar|\bvet\b|aesthetic|dermatolog|ivf|radiolog|drugstore|health care|medicine|therapy centre|therapy center'),
    ('Education & Childcare', r'nurser|kindergarten|daycare|day care|school|education|edutech|ed-tech|training (cent|institute)|institute|tutor|academy(?!.*(sport|football|tennis|swim|padel|martial))|learning cent|early learning'),
    ('Fitness & Sports', r'\bgym\b|fitness|pilates|yoga|padel|kickbox|muay thai|martial|boxing|crossfit|sports?\b|swim|tennis|football|watersport|climbing|dance studio|\bmma\b|jiu'),
    ('Beauty & Wellness', r'salon|\bspa\b|barber|beauty|nail|massage|grooming|wellness|hair|lash|brow|cosmetic|personel care|personal care|moroccan bath|hammam|float therapy'),
    ('Food & Beverage', r'restaurant|caf[eé]|coffee|bakery|bakeri|kitchen|food|f ?& ?b|juice|catering|shisha|hookah|lounge|\bbar\b|pub\b|butcher|deli\b|grill|pizza|burger|shawarma|cafeteria|dessert|ice cream|tea\b|karak|sweets|confection|chocolate|honey|beverage|dining|bistro|eatery|cloud kitchen|nightclub|night club|club\b(?!.*(padel|sport|beach club))'),
    ('Automotive & Transport', r'cruise|ship (repair|management)|car rental|rent a car|rent-a-car|limo|limousine|chauffeur|garage|auto\b|automotive|car (care|wash|repair|service|detailing|parts|showroom|dealership)|tyre|tire|vehicle|transport|logistic|freight|cargo|courier|delivery|fleet|taxi|bus\b|truck|trailer|yacht|boat|marine|shipping|moving|movers|tow'),
    ('Manufacturing & Industrial', r'factory|manufactur|plant\b|industrial|warehouse|recycl|printing|press\b|fabricat|workshop|steel|alumin|plastic|packaging|carpentry|joinery|furniture (factory|manufact)|textile|garment|mill\b|foundry|cement|chemical|oil\b|lubricant|bottling'),
    ('Construction & Engineering', r'contracting|construction|contractor|fit[- ]?out|interior|engineering|\bmep\b|hvac|electromechanical|tiling|plumbing|electrical|civil|scaffold|building material|landscap|pool|swimming pool|decor|renovation|maintenance (company|services)|facility management|facilities management'),
    ('Technology & Media', r'\bit (company|services|solutions|firm|business)|software|\btech\b|technology|saas|\bapps?\b|mobile app|online (platform|marketplace|business)|marketplace platform|digital (agency|marketing|media)|e-?commerce|website|marketing agency|advertis|media|production house|film|studio|creative agency|branding|seo\b|cyber|data cent|telecom|\bai\b|gaming|esports|recording'),
    ('Retail & Trading', r'retail|shop|store|boutique|supermarket|grocery|groceries|hypermarket|mini ?mart|baqala|showroom|trading|wholesale|distribut|import|export|general trading|fashion|apparel|clothing|abaya|jewel|gold|watch|mobile phone|electronics|flower|florist|gift|toy|pet\b|pets|stationery|optical shop|vape|tobacco|furniture|perfume|cosmetics store'),
    ('Financial Services', r'wealth management|asset management|fund management|fintech|financial services|insurance (broker|company)|exchange house|money exchange|remittance|investment firm|dfsa|\bfsra\b|accounting firm|audit firm|brokerage firm|payment'),
    ('Business & Professional Services', r'law firm|legal consult|consult|accounting|audit|bookkeep|legal|law firm|recruit|manpower|staffing|hr\b|cleaning|pest|laundry|dry clean|security|travel|tourism|tour\b|event|wedding|pro services|typing|document clearing|business setup|company formation|insurance|real estate brokerage|property management|brokerage|agency|services company|translation|visa'),
    ('Leisure & Entertainment', r'entertainment|amusement|play ?area|kids play|soft[- ]?play|trampoline|arcade|cinema|escape room|bowling|karaoke|theme park|park\b|beach club|leisure|recreation'),
    ('Licences & Shell Companies', r'licen[cs]e (for sale|only)|trade licen[cs]e|shell company|ready company|company for sale with|llc for sale|free ?zone company|establishment card|existing company'),
    ('Agriculture', r'farm|agricultur|nursery plants|greenhouse|poultry|livestock|fish'),
]
def sector_of(*texts):
    for txt in texts:
        t = (txt or '').lower()
        if not t.strip(): continue
        for name, pat in SECTORS:
            if re.search(pat, t): return name
    return 'Other'

def deal_of(*texts):
    t = ' '.join(x for x in texts if x).lower()
    if re.search(r'franchise', t): return 'Franchise'
    if re.search(r'partial stake|stake sale|% (stake|share|equity)|equity stake|shares? for sale|partnership|partner (required|wanted|needed)|looking for (a )?partner|co-?investor', t): return 'Partial stake / partner'
    if re.search(r'investment required|investor (required|wanted|needed)|seeking (investment|investor)|looking for investor|funding|raise capital|business loan|strategic investment', t): return 'Investment sought'
    if re.search(r'asset sale|assets? for sale|equipment for sale|machinery for sale', t): return 'Asset sale'
    if re.search(r'monthly rent|yearly lease|for (rent|lease)\b|lease amount|sublease|sub-lease|takeover of (shop|space)', t): return 'Lease / rent'
    if re.search(r'licen[cs]e (for sale|only)|shell company|ready company|trade licen[cs]e for sale|existing company with', t): return 'Licence / company'
    return 'Business sale'

# text extraction of figures
UNIT = r'(?:million|mn|mil|m|k|thousand|bn|b)'
AMT = r'(?:(?:AED|Dhs?\.?|USD|US\$|\$)\s?(\d[\d,]*\.?\d*)\s*(' + UNIT + r')?\b|(\d[\d,]*\.?\d*)\s*(' + UNIT + r')?\s*(?:AED|dirhams?|USD|\$))'
RANGE = AMT + r'(?:\s*(?:to|-|–|and|~)\s*(?:AED|Dhs?\.?|USD|\$)?\s?(\d[\d,]*\.?\d*)\s*(' + UNIT + r')?\b)?'
MULT = {'million': 1e6, 'mn': 1e6, 'mil': 1e6, 'm': 1e6, 'k': 1e3, 'thousand': 1e3, 'bn': 1e9, 'b': 1e9}
def _val(num, unit):
    return float(num.replace(',', '')) * MULT.get((unit or '').lower(), 1)

FIELD_KEYS = {
    'rev': r'(?:annual |yearly |monthly |average monthly |avg\.? monthly |total )?(?:revenue|turnover|sales|gross sales|income|billing)s?',
    'profit': r'(?:annual |yearly |monthly |average monthly |net )?(?:net profit|net income|net earnings|cash ?flow|ebitda|profit|earnings|owner\'?s? (?:benefit|earnings)|\bsde\b)',
    'rent': r'(?:annual |yearly |monthly )?(?:rent|lease (?:amount|cost|rent))',
    'price': r'(?:asking|selling|sale|sell)\s*price|price',
    'costs': r'(?:total |monthly |annual |yearly |average monthly |fixed |operating |running )?(?:expenses|overheads|operating costs?|running costs?|fixed costs?|costs)',
    'inv_val': r'(?:stock|inventory)(?: value)?(?: approx\.?)?',
}
def find_amount(text, key):
    """Amount after a field keyword (within 40 chars). Handles ranges and monthly figures."""
    for m in re.finditer(r'\b' + FIELD_KEYS[key] + r'\b', text, re.I):
        before = text[max(0, m.start() - 18):m.start()].lower()
        if key == 'rev' and re.search(r'(net|gross)\s*$', before): continue
        if key == 'profit' and re.search(r'gross\s*$', before): continue
        seg = text[m.end():m.end() + 45]
        a = re.search(RANGE, seg, re.I)
        if not a or re.search(r'[.;•|]\s', seg[:a.start()]): continue
        raw = a.group(0)
        if re.search(r'%', seg[a.end():a.end() + 2]): continue
        if a.group(1): v1, u1 = a.group(1), a.group(2)
        else: v1, u1 = a.group(3), a.group(4)
        v = _val(v1, u1 or a.group(6))
        note = ''
        if a.group(5):
            v2 = _val(a.group(5), a.group(6) or u1)
            if v2 > v: v = (v + v2) / 2; note = 'range midpoint'
        if re.search(r'USD|\$', raw): v *= USD; note = (note + ', ' if note else '') + 'USD→AED'
        ctx = text[max(0, m.start() - 15):m.end() + a.end() + 12].lower()
        monthly = bool(re.search(r'month|monthly|per mo\b|/mo\b|\bp\.?m\.?\b|/m\b', ctx)) and not re.search(r'annual|yearly|per year|/yr|p\.a\.', ctx)
        if v >= 1000: return int(v), monthly, note, (m.start(), m.end() + a.end())
    if key != 'price':
        for a in re.finditer(AMT + r'\s*(?:\+\s*)?(?:in\s+|of\s+)?(?:annual\s+|yearly\s+|monthly\s+)?' + FIELD_KEYS[key] + r'\b', text, re.I):
            num, unit = (a.group(1), a.group(2)) if a.group(1) else (a.group(3), a.group(4))
            v = _val(num, unit)
            if re.search(r'USD|\$', a.group(0)): v *= USD
            monthly = bool(re.search(r'month', text[a.start():a.end() + 12], re.I))
            if v >= 1000: return int(v), monthly, ('USD→AED' if re.search(r'USD|\$', a.group(0)) else ''), a.span()
    return None, False, '', None

def text_figures(text):
    out, notes, spans = {}, [], []
    t = text or ''
    for key in ('price', 'rev', 'profit', 'rent', 'costs', 'inv_val'):
        v, monthly, note, span = find_amount(t, key)
        if v:
            if monthly and key not in ('price', 'inv_val'):
                v *= 12; note = (note + ', ' if note else '') + 'monthly ×12'
            out[key] = v; spans.append(span)
            if note: notes.append(f'{key}: {note}')
    m = re.search(r'(\d[\d,]*\.?\d*)\s*\+?\s*(sq\.?\s*ft\.?|sqft|square f(?:ee|oo)t|sq\.? feet|sft)', t, re.I)
    if m: out['size'] = int(float(m.group(1).replace(',', ''))); spans.append(m.span())
    else:
        m = re.search(r'(\d[\d,]*\.?\d*)\s*(sq\.?\s*m\b|sqm|square met(?:er|re)s?|m2|m²)', t, re.I)
        if m: out['size'] = int(float(m.group(1).replace(',', '')) * 10.764); spans.append(m.span())
    m = re.search(r'(?:established|since|founded|operating since|trading since|in business since|est\.?|year of establishment:?)\s*(?:in\s*)?(?:[A-Za-z]+\s)?((?:19[6-9]|20[0-2])\d)\b', t, re.I)
    if m: out['est'] = int(m.group(1)); spans.append(m.span())
    m = re.search(r'\b(\d{1,4})\+?\s*(?:full[- ]time\s*)?(?:staff|employees|team members|workers|people|trained staff)\b', t, re.I) or \
        re.search(r'(?:staff|employees|team)\s*(?:of|:)\s*(\d{1,4})\b', t, re.I)
    if m: out['staff'] = int(m.group(1)); spans.append(m.span())
    m = re.search(r'\b(\d{1,3}|two|three|four|five|six|seven|eight|nine|ten)\s*(?:operating\s*|running\s*)?(?:branches|outlets|locations|stores|shops|clinics|sites|units)\b', t, re.I) or \
        re.search(r'\b(two|2)[- ]branch', t, re.I)
    if m:
        w = m.group(1).lower(); out['branches'] = int(w) if w.isdigit() else ['two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'].index(w) + 2
    m = re.search(r'(?:seating(?: capacity)?(?: of| for)?:?\s*(\d{2,4}))|(\d{2,4})\s*(?:seats|covers|seating)', t, re.I)
    if m: out['seats'] = int(m.group(1) or m.group(2))
    m = re.search(r'lease (?:valid |runs |running )?(?:until|till|to|expir\w*(?: in| on)?)\s*(?:\w+\s)?((?:20[2-4])\d)', t, re.I)
    if m: out['lease_until'] = int(m.group(1))
    return out, notes

LABEL_RE = re.compile(r'(?<![A-Za-z])((?:[A-Z][A-Za-z&/().]*\s){0,3}[A-Z][A-Za-z&/().]*)\s*:\s+')
FACT_WORDS = r'expenses|overheads|costs|stock value|inventory value|price|rent|revenue|turnover|sales|profit|cash ?flow|ebitda|income|size|area|sq ?ft|sqm|staff|employees|established|year|location|business type|seating|capacity|investment|roi'
def summarize(text, found=None, title=''):
    """Remove the parts of a description that only restate figures now held in columns."""
    if not text: return ''
    lines = []
    for l in text.split('\n'):
        l = l.strip()
        if not l: continue
        if len(l.split()) <= 6 and not re.search(r'[.!?:]$|\d', l): continue          # section headings
        if re.fullmatch(r'(business for sale|for sale|urgent sale|hot deal|great opportunity)[!. ]*', l, re.I): continue
        letters = [c for c in l if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8 and len(letters) > 12: l = l.capitalize()
        lines.append(l if re.search(r'[.!?:;]$', l) else l + '.')
    text = ' '.join(lines)
    t = re.sub(r'\b[Ss]q\.\s*[Ff]t\.?', 'sq ft', text)
    t = re.sub(r'\b(No|Approx|approx|Est|est|Mr|Dr|St)\.\s', r'\1 ', t)
    t = re.sub(r'\s*\b(Business Highlights|Key Highlights|Key Details|The numbers|Highlights|Key Points|Key Features|Financials|Overview|Details)\s*:\s*', '. ', t, flags=re.I)
    # break "Label: value" lists into their own pieces
    t = LABEL_RE.sub(lambda m: '\n' + m.group(1) + ': ', t)
    pieces = []
    for line in t.split('\n'):
        for p in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“])|\s+[•·|]\s+|\s+[-–]\s+(?=[A-Z])', line):
            pieces.append(p)
    keep = []
    for p in pieces:
        p = p.strip(' .;,-–')
        if not p: continue
        lab = re.match(r'^([A-Za-z&/(). ]{2,40}):\s*(.*)$', p)
        if lab:
            label, val = lab.group(1).lower(), lab.group(2)
            if found is not None and re.search(r'^location|^area$|^address', label) and not re.search(r'\d', val[:3]): found.setdefault('area', val.split('.')[0][:40].strip())
            if found is not None and re.search(r'business type|^type$|^category', label): found.setdefault('type', val.split('.')[0][:40].strip())
            if re.search(FACT_WORDS, label):
                # keep any prose that ran on after the figure
                a = re.search(AMT + r'|\d[\d,]*\s*(?:sq ft|sqft|sqm)|\b(19|20)\d\d\b|\b\d{1,4}\b', val, re.I)
                rest = val[a.end():].strip(' .,;') if a else ''
                if rest and re.match(r'[A-Z]', rest) and len(rest) > 25: keep.append(rest)
                continue
        has_fig = re.search(AMT, p, re.I) or re.search(r'\d[\d,]*\s*(sq ft|sqft|sqm)|\b\d+\s*(staff|employees)\b', p, re.I)
        if has_fig and len(p) < 170 and re.search(FACT_WORDS, p, re.I): continue
        if re.fullmatch(r'(sq\.?\s*ft|sqft|aed|sqm)\.?', p, re.I) or len(p) < 4: continue
        if title and fuzz.token_set_ratio(p.lower(), title.lower()) >= 90 and len(p) < len(title) + 40: continue
        if re.search(r'business for sale[!.]*$', p, re.I) and len(p) < 120: p = re.sub(r'[-–|,]?\s*business for sale[!.]*$', '', p, flags=re.I).strip()
        if not p: continue
        if re.fullmatch(r'(serious (buyers|inquiries|enquiries) only|contact (us )?(for|now).*|call.*|whatsapp.*|dm .*|for more (details|info).*|(price )?negotiable|urgent sale|more details.*|full details.*nda.*|details (are )?shared.*)', p, re.I): continue
        keep.append(p)
    out = '. '.join(keep)
    if len(out) < 40:
        first = re.split(r'(?<=[.!?])\s+(?=[A-Z])', re.sub(r'\b[Ss]q\.\s*[Ff]t\.?', 'sq ft', text).strip())[0]
        out = (first if len(first) < 300 else first[:297] + '…') + ('. ' + out if out else '')
    out = re.sub(r'(^|\s)#+\s*', r'\1', out)
    out = re.sub(r'\s+', ' ', out).replace('..', '.').strip()
    if out and out[-1] not in '.!?…': out += '.'
    return out

# finer sub-sector from text, used when a site gives none
SUBS = [('Restaurant', r'restaurant|dining|eatery|grill|bistro'), ('Café / coffee shop', r'caf[eé]|coffee|cafeteria'), ('Cloud / central kitchen', r'cloud kitchen|central kitchen|commercial kitchen'),
        ('Bakery / desserts', r'bakery|dessert|sweets|ice cream|chocolate|patisserie'), ('Shisha lounge / bar / club', r'shisha|hookah|lounge|\bbar\b|pub\b|nightclub|night club'),
        ('Supermarket / grocery', r'supermarket|grocery|groceries|hypermarket|mini ?mart|baqala'), ('Pharmacy', r'pharmac|drugstore'), ('Dental clinic', r'dental|dentist'),
        ('Aesthetic clinic', r'aesthetic|dermatolog|cosmetic clinic'), ('Polyclinic / medical centre', r'polyclinic|medical cent|clinic'), ('Home healthcare', r'home ?care|home health|nursing'),
        ('Laboratory', r'\blab\b|laborator'), ('Optical', r'optical|optician'), ('Veterinary / pet', r'veterinar|\bvet\b|\bpets?\b|grooming.*pet|pet.*grooming'),
        ('Nursery / daycare', r'nurser|daycare|day care|kindergarten'), ('School', r'\bschool'), ('Training centre', r'training|institute|tutor|learning cent'),
        ('Gym / fitness', r'\bgym\b|fitness'), ('Pilates / yoga studio', r'pilates|yoga'), ('Padel / sports club', r'padel|tennis|football|sports club|academy'), ('Martial arts', r'kickbox|muay thai|martial|boxing|mma|jiu'),
        ('Ladies salon', r'ladies salon|ladies beauty|women.?s salon|beauty salon|beauty cent'), ('Gents salon / barber', r'barber|gents|men.?s salon|grooming lounge'), ('Spa / massage', r'\bspa\b|massage|wellness|moroccan bath'), ('Nail / lash', r'nail|lash|brow'),
        ('Car rental', r'car rental|rent a car|rent-a-car'), ('Limousine / chauffeur', r'limo|chauffeur'), ('Garage / car services', r'garage|auto (service|repair)|car (care|wash|repair|service|detailing)|tyre|workshop'),
        ('Logistics / transport', r'logistic|freight|cargo|courier|delivery|transport|trucking|shipping'), ('Yacht / boat', r'yacht|boat|marine'),
        ('Toys / kids retail', r'toy shop|toy store|toys'), ('E-commerce', r'e-?commerce|online store|shopify|amazon seller|noon seller'), ('IT / software', r'\bit\b|software|saas|tech\b|technology|app\b'), ('Marketing / media', r'marketing|advertis|media|production|studio|branding'),
        ('Trading / distribution', r'trading|wholesale|distribut|import|export'), ('Fashion / boutique', r'fashion|boutique|apparel|clothing|abaya|kidswear'), ('Flower / gift shop', r'flower|florist|gift'),
        ('Furniture', r'furniture'), ('Factory / manufacturing', r'factory|manufactur|plant\b|production line'), ('Warehouse', r'warehouse'), ('Recycling', r'recycl'),
        ('Contracting / fit-out', r'contracting|fit[- ]?out|interior|renovation|construction|tiling|mep\b'), ('Cleaning / facilities', r'cleaning|facility|facilities|pest'), ('Laundry', r'laundry|dry clean'),
        ('Events', r'event|wedding'), ('Travel / tourism', r'travel|tour'), ('Hotel', r'\bhotel'), ('Hotel apartments', r'hotel apartment|serviced apartment'), ('Staff accommodation', r'labou?r|staff accommodation'),
        ('Residential building', r'residential (building|tower)'), ('Commercial building', r'commercial building'), ('Kids entertainment', r'kids|play area|soft[- ]?play|trampoline|amusement'),
        ('Trade licence / company', r'licen[cs]e|shell company|ready company')]
def sub_of(text):
    t = (text or '').lower()
    for name, pat in SUBS:
        if re.search(pat, t): return name
    return ''

AREAS = ['Business Bay', 'JLT', 'Jumeirah Lake Towers', 'Jumeirah Village Circle', 'JVC', 'Dubai Marina', 'JBR', 'Palm Jumeirah', 'Downtown Dubai', 'DIFC', 'Al Quoz', 'Deira', 'Bur Dubai',
         'Al Karama', 'Karama', 'Al Barsha', 'Barsha Heights', 'TECOM', 'Motor City', 'Sports City', 'Dubai Silicon Oasis', 'Mirdif', 'Al Qusais', 'Jebel Ali', 'JAFZA', 'Dubai Investment Park',
         'Arjan', 'Meydan', 'International City', 'Al Garhoud', 'Media City', 'Dubai Media City', 'Production City', 'Al Wasl', 'Umm Suqeim', 'Al Jaddaf', 'Ras Al Khor', 'Satwa', 'Oud Metha',
         'Dubai Hills', 'Al Furjan', 'Dubai South', 'Al Nahda', 'City Walk', 'Dubailand', 'Nad Al Hamar', 'Al Warqa', 'Al Rigga', 'Naif', 'Al Mamzar', 'Festival City', 'Dubai Creek',
         'Damac Hills', 'Liwan', 'Azizi Riviera', 'Al Sufouh', 'Discovery Gardens', 'Dubai Mall', 'Mall of the Emirates', 'Sheikh Zayed Road', 'Jumeirah', 'Mussafah', 'Khalifa City',
         'Al Reem Island', 'Reem Island', 'Yas Island', 'Al Ain', 'Muwaileh', 'Al Majaz', 'Al Khan', 'Rolla', 'Al Taawun', 'Al Qasimia', 'Industrial Area', 'Al Jurf', 'Al Nuaimiya',
         'Al Rashidiya', 'Al Hamra', 'Al Marjan']
def area_of(text):
    t = text or ''
    for a in AREAS:
        if re.search(r'\b' + re.escape(a) + r'\b', t, re.I): return a
    return ''

# ---------------- load sources ----------------
rows = []
def add(**k):
    base = dict(costs=None, branches=None, seats=None, lease_until=None, ref='', title='', sector_src='', sub='', loc='', deal_hint='', price=None, rev=None, profit=None, rent=None,
                size=None, est=None, staff=None, listed='', desc='', notes=[])
    base.update(k); rows.append(base)

def toint(x):
    try: return int(float(str(x).replace(',', ''))) if str(x).strip() not in ('', 'None') else None
    except ValueError: return None

# existing sheet (businessesforsale.ae)
def _bfs_ae_rows():
    p = '/home/claude/BFS listings.csv'
    if os.path.exists(p) and not os.path.exists(D + 'bfs_scrape_0_businessesforsale_ae.json'):
        yield from csv.DictReader(open(p)); return
    for x in load('bfs_scrape_0_businessesforsale_ae.json'):
        yield {'Ref': x['ref'], 'Business': x['name'], 'Sector': x['sector'], 'Category': x['category'], 'Location': x['location'],
               'Asking price (AED)': x['pricenum'], 'Size (sq ft)': '', 'Annual rent (AED)': '', 'Revenue (AED)': '', 'Net profit (AED)': '',
               'Summary': '', 'Listing URL': x['url']}
if True:
    for r in _bfs_ae_rows():
        add(src='businessesforsale.ae', ref=r['Ref'], title=r['Business'], sector_src=r['Sector'] + ' ' + r['Category'], sub=r['Category'],
            loc=r['Location'], price=toint(r['Asking price (AED)']), size=toint(r['Size (sq ft)']), rent=toint(r['Annual rent (AED)']),
            rev=toint(r['Revenue (AED)']), profit=toint(r['Net profit (AED)']), desc=r['Summary'], url=r['Listing URL'])

for x in load('bfs_scrape_1_businessesforsale.json'):
    f = x.get('f', {})
    is_fr = '/franchises/' in x['u'] or 'Franchise Fee' in f
    notes = []
    p, n = money(f.get('Asking Price') or f.get('Real Property'), 'price')
    if n: notes.append(n)
    rv, n = money(f.get('Revenue'), 'revenue'); notes += [n] if n else []
    cf, n = money(f.get('Cash Flow'), 'profit'); notes += [n] if n else []
    if f.get('Cash Flow') and cf: notes.append('profit = cash flow')
    extra = [f'{k}: {f[k]}' for k in ('Franchise Fee', 'Minimum Investment', 'Total Investment') if f.get(k)] if is_fr else []
    if f.get('Lease') and f['Lease'] != 'Undisclosed': extra.append('Lease: ' + f['Lease'])
    desc = ' · '.join(extra + [x.get('d') or ''])
    add(src='uae.businessesforsale.com', title=x['t'], deal_hint='franchise' if is_fr else '', loc=x.get('loc', ''), price=None if is_fr else p,
        rev=rv, profit=cf, desc=desc, url=x['u'].split('?')[0] if is_fr else x['u'], notes=notes)

for x in load('bfs_scrape_2_dubizzle.json'):
    t = x['t'] if isinstance(x['t'], str) else (x['t'] or {}).get('en', '')
    add(src='dubizzle', title=t, sub=x.get('cat', ''), loc=x.get('loc', ''), price=toint(x.get('price')), listed=x.get('date', ''), url=x['u'])

bxb_en = {e['u']: e for e in load('bfs_enrich_bxb.json')}
for x in load('bfs_scrape_3_bxb.json'):
    e = bxb_en.get(x['u'], {})
    p, n = money(e.get('asking price') or x.get('price'), 'price')
    rv = None
    for k, v in e.items():
        if k.startswith('annual revenue'): rv, _ = money(v)
    prof = None
    for k, v in e.items():
        if k.startswith('annual profit') or k.startswith('annual net profit'):
            prof, _ = money(v if not v.startswith('Subscribe') else '')
    sec = e.get('sector & subsector', '')
    est = toint(e.get('year established')) if re.match(r'^\d{4}$', e.get('year established', '') or '') else None
    staff = toint(e.get('number of employees')) if re.match(r'^\d+$', e.get('number of employees', '') or '') else None
    desc = ' · '.join(filter(None, [e.get('products and services', ''), e.get('business attributes', ''), x.get('tags', '')]))
    add(src='bxb.ae', ref=e.get('ref', ''), title=x['t'], sector_src=sec, sub=sec.split(':')[-1].strip() if sec else '', loc=e.get('emirate', ''),
        deal_hint=(e.get('business sale type', '') + ' ' + (e.get('% of shares for sale', '') if e.get('% of shares for sale', '100%') != '100%' else '')),
        price=p, rev=rv, profit=prof, est=est, staff=staff, desc=desc, url=x['u'], notes=[n] if n else [])

tob_en = {e['u']: e for e in load('bfs_enrich_tobuz.json')}
for x in load('bfs_scrape_4_tobuz.json'):
    e = tob_en.get(x['u'], {})
    cat = e.get('cat') or re.sub(r'^Business For Sale Of\s*|\.\.\.|\s+At$', '', x.get('cat', '')).strip()
    add(src='tobuz', ref='L-' + x['id'], title=x['t'], sector_src=cat + ' ' + e.get('sub', ''), sub=e.get('sub', ''), loc=x.get('loc', ''),
        price=money(x.get('price'))[0], est=toint(e.get('est')) if re.match(r'^(19|20)\d\d$', e.get('est', '') or '') else None,
        staff=toint(e.get('staff')) if re.match(r'^\d+$', e.get('staff', '') or '') and int(e['staff']) > 0 else None,
        listed=parse_date(e.get('posted', '')), desc=e.get('desc', ''), url=x['u'])

for x in load('bfs_scrape_5_uaebusinessforsale.json'):
    p = x.get('price', '')
    desc = x.get('desc', '') or ''
    if p and not money(p)[0]: desc = f'Asking price range: {p}. ' + desc
    add(src='uaebusinessforsale.ae', title=x['t'], loc=x.get('loc', ''), price=money(p)[0], rev=money(x.get('rev'))[0], desc=desc, url=x['u'])

ace_en = {e['u']: e for e in load('bfs_enrich_aceelites.json')}
for x in load('bfs_scrape_6_aceelites_v2.json'):
    e = ace_en.get(x['u'], {})
    t = e.get('title') or x['t']
    if not t or t.endswith('…'): t = x['u'].rstrip('/').split('/')[-1].replace('-', ' ').capitalize()
    add(src='aceelites', title=t, sector_src=x.get('cat', ''), sub=x.get('cat', ''), loc=e.get('loc') or x.get('loc', ''), price=money(x.get('price'))[0],
        size=toint(x.get('size')), desc=e.get('desc', ''), url=x['u'])

for x in load('bfs_scrape_7_smergers.json'):
    deal = x.get('deal', '')
    p, n = money(x.get('dealval')) if deal in ('Business for Sale', 'Asset Sale', 'Partial Stake Sale') else (None, '')
    extra = []
    if deal and deal not in ('Business for Sale',): extra.append(f"{deal}: {x.get('dealval', '')}")
    if x.get('ebitda') and x['ebitda'] != 'Nil': extra.append('EBITDA margin ' + x['ebitda'])
    add(src='smergers', title=x['t'], loc=x.get('loc', ''), deal_hint=deal, price=p, rev=money(x.get('sales'))[0],
        desc=' · '.join(extra + [x.get('short') or '']), url=x['u'], notes=(['revenue = run-rate sales'] if money(x.get('sales'))[0] else []) + ([n] if n else []))

for x in load('bfs_scrape_8_bizquartz.json'):
    cur = (x.get('cur') or 'AED').upper()
    p, n = money(f"{cur} {x.get('price')}" if x.get('price') else None, 'price')
    size = None
    if x.get('size') and str(x.get('unit') or 'SQFT').upper() == 'SQFT': size = toint(x['size'])
    add(src='bizquartz', ref=x.get('ref') or '', title=x['t'], sector_src=(x.get('sector') or '') + ' ' + (x.get('sub') or ''), sub=x.get('sub') or '',
        loc=x.get('loc') or '', price=p, size=size, rent=money(x.get('rent'))[0], rev=money(x.get('turnover'))[0], profit=money(x.get('profit'))[0],
        listed=parse_date(x.get('created', '')), desc=x.get('desc', ''), url=x['u'], notes=[n] if n else [])

for x in load('bfs_scrape_10_se2invest.json'):
    if x.get('sold'): continue
    add(listed=x.get('listed') or '', src='se2invest.ae', title=x.get('t') or '', loc=x.get('loc') or '', price=money(x.get('price'))[0], rev=money(x.get('rev'))[0],
        staff=toint(x.get('staff')) if str(x.get('staff') or '').strip().isdigit() and str(x.get('staff')) != '0' else None, desc=x.get('text', '') or '', url=x['u'])

for x in load('bfs_scrape_9_sellanybiz_v2.json'):
    add(src='sellanybiz', title=x['t'], sector_src=x.get('sector', ''), sub=x.get('sector', ''), loc=x.get('loc', ''), price=money(x.get('price'))[0],
        rev=money(x.get('rev'))[0], profit=money(x.get('profit'))[0], est=toint(x.get('est')), staff=toint((x.get('staff') or '').split(' ')[0]), url=x['u'])

print('raw', len(rows), Counter(r['src'] for r in rows), file=sys.stderr)


# ---------------- page details ----------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import details as DET
DETAILS = DET.build()
TEXTF = ['rating', 'years_trading', 'real_estate', 'lease_terms', 'management', 'reason', 'hours', 'relocatable', 'support', 'expansion', 'competition', 'premises',
         'shares', 'legal', 'listed_by', 'franchise', 'capacity', 'growth', 'fin_by_year', 'readiness', 'assets_incl']
MAP = [  # (regex on lower-case label, field, kind)
    (r'^(asking price|selling price|price|q: what is the asking price\?|lease asking price|asking_price)$', 'price', 'money'),
    (r'^(sales revenue|annual revenue.*|revenue|turnover|business turnover|reported sales|annual sales|yearly revenue)$', 'rev', 'money'),
    (r'^(monthly revenue|monthly sales|average monthly sales|monthly turnover)$', 'rev', 'money_m'),
    (r'^(run rate sales)$', 'rev_rr', 'money'),
    (r'^(fy revenue)$', 'rev', 'money'),
    (r'^(cash flow|net profit|annual profit.*|profit|annual net profit|yearly profit|net income)$', 'profit', 'money'),
    (r'^(monthly profit|monthly net profit|monthly income)$', 'profit', 'money_m'),
    (r'^(fy ebitda)$', 'ebitda', 'money'),
    (r'^(ebitda margin|profit margins?|net margin)$', 'margin', 'text'),
    (r'^(leasehold rent|annual rent|lease rent|yearly rent|rent|lease price|rent amount)$', 'rent', 'money'),
    (r'^(monthly rent)$', 'rent', 'money_m'),
    (r'^(size in square feet|area size|size|office size|shop size|area|built up area|plot size|total area)$', 'size', 'size'),
    (r'^(year established|years established|established|year of establishment|established in|businessage)$', 'est', 'year'),
    (r'^(employees|number of staffs?|staff|number of employees|no of employee|team size)$', 'staff', 'count'),
    (r'^(capacity|seating capacity|students enrolled|total keys|number of rooms|seats)$', 'capacity', 'text'),
    (r'^(real estate)$', 'real_estate', 'text'),
    (r'^(lease terms|tenancy validity|tenancy contract|lease expiry|lease validity|lease)$', 'lease_terms', 'text'),
    (r'^(management type)$', 'management', 'text'),
    (r'^(reasons? for sell?ing|reason for sale|rfs|reason of selling|reasonforsale|why is the business for sale\??)$', 'reason', 'text'),
    (r'^(trading hours|opening hours|working hours)$', 'hours', 'text'),
    (r'^(relocatable)$', 'relocatable', 'text'),
    (r'^(support & training|training)$', 'support', 'text'),
    (r'^(expansion potential)$', 'expansion', 'text'),
    (r'^(competition / market)$', 'competition', 'text'),
    (r'^(premises details|.*facilities & features|premises features & facilities|facilities|business features|keyfeatures)$', 'premises', 'text'),
    (r'^(assets value|asset value|furniture / fixtures value|physical assets|equipment value)$', 'assets_val', 'money'),
    (r'^(inventory / stock value|inventory value|stock value)$', 'inv_val', 'money'),
    (r'^(% of shares for sale)$', 'shares', 'text'),
    (r'^(legal entity|licen[cs]e type|activities in licen[cs]e|license|licensed activity|operating authority)$', 'legal', 'text'),
    (r'^(listed by)$', 'listed_by', 'text'),
    (r'^(franchise fee|minimum investment|total investment|minimum liquid capital|franchise terms|financing)$', 'franchise', 'text'),
    (r'^(growth opportunities)$', 'growth', 'text'),
    (r'^(financials by year)$', 'fin_by_year', 'text'),
    (r'^(exit readiness score \(/100\))$', 'readiness', 'text'),
    (r'^(business sale type)$', 'deal_hint', 'text'),
    (r'^(sector & subsector)$', 'sector_src', 'text'),
    (r'^(business type|business sub category|industries)$', 'sub_hint', 'text'),
    (r'^(location|emirate)$', 'loc_hint', 'text'),
    (r'^(furniture / fixtures and inventory / stock included|includes|the sale includes the following|intangible assets|tangible assets|what is included in the sale\??)$', 'assets_incl', 'text'),
    (r'^(posted on|posted|date posted|listed on)$', 'listed', 'date'),
    (r'^(daily sales?|average daily sales?)$', 'rev', 'money_d'),
    (r'^(monthly expenses|monthly costs?|monthly operating costs?|monthly overheads|total monthly overheads)$', 'costs', 'money_m'),
    (r'^(total expenses|annual expenses|yearly expenses|operating costs)$', 'costs', 'money'),
    (r'^(monthly salaries|monthly utilities|monthly accommodation|monthly misc\. costs)$', 'costs_parts', 'money_m'),
    (r'^(stock approx\.?|stock|stock value approx\.?)$', 'inv_val', 'money'),
    (r'^(area sq ?ft|shop area|built[- ]up area)$', 'size', 'size'),
    (r'^(no of years trading|years trading)$', 'years_trading', 'text'),
    (r'^(locations)$', 'loc_hint', 'text'),
    (r'^(overall rating)$', 'rating', 'text'),
    (r'^(landmark)$', 'loc_hint2', 'text'),
    (r'^(disclaimer|business turnover|gross profit|type|listing type|listing category|pricing|keywords)$', None, 'skip'),
    (r'^(reason|tags|local time|user verification|documents|business name|name, phone, email|listing id|franchise id|status|q: .*|fy year|business details|key highlights|business highlights|highlights|note|fyi|related documents|business|type|price on request)$', None, 'skip'),
]
CMAP = [(re.compile(p), f, k) for p, f, k in MAP]
def size_val(v):
    m = re.search(r'(\d[\d,]*\.?\d*)\s*(sq\.?\s*m\b|sqm|square met|m2|m²)', v, re.I)
    if m: return int(float(m.group(1).replace(',', '')) * 10.764)
    m = re.search(r'(\d[\d,]*\.?\d*)', v)
    return int(float(m.group(1).replace(',', ''))) if m else None

BQ = {'rent': 'rent', 'turnover': 'revenue', 'profit': 'profit', 'reasonforsale': 'reason for sale', 'training': 'training',
      'license': 'license', 'keyfeatures': 'keyfeatures', 'businessage': 'businessage', 'fitting': 'fittings', 'audit_report': 'audit report',
      'negotiable': 'negotiable', 'cparking': 'parking', 'brandusp': 'brand usp', 'brandname': 'brand', 'warranty': 'warranty', 'specs': 'specs',
      'buyerprofile': 'ideal buyer', 'keybuyerrequirement': 'buyer requirement', 'financialaudit': 'financial audit', 'shop_size': 'size', 'exclusive': 'exclusive listing',
      'total_staff': 'staff', 'landmark': 'landmark', 'salary': 'monthly salaries', 'utilities': 'monthly utilities', 'accomodation': 'monthly accommodation', 'misc': 'monthly misc. costs', 'businessname': 'business name', 'website': 'website'}

def apply_details(r):
    d = DETAILS.get(r['url']) or DETAILS.get(r['url'].split('?')[0]) or DETAILS.get(r['url'].rstrip('/') + '/')
    if not d: return
    r['has_detail'] = True
    kv = dict(d.get('kv', {}))
    if d.get('fields'):  # bizquartz
        c = (d['fields'].get('country') or '').strip().lower()
        if c and c not in ('united arab emirates', 'uae'): r['outside'] = True
        for k, v in d['fields'].items():
            if k in BQ and str(v).strip() not in ('', '0', 'None', 'null', 'false', 'False', 'Available on Request', 'Profit', 'Turnover'):
                kv[BQ[k]] = 'yes' if str(v) == 'True' else str(v)
    other = []
    for label, val in kv.items():
        val = clean_text(val)
        if not val or re.fullmatch(r'(on request|undisclosed|n/?a|-|—|not disclosed|subscribe to access data|available after connect)', val, re.I): continue
        lab = label.lower().strip(' :')
        hit = None
        for rx, f, kind in CMAP:
            if rx.match(lab): hit = (f, kind); break
        if not hit:
            if not d.get('kv_from_desc') and len(val) < 250 and len(label.split()) <= 5 and not re.search(r'^(q: )', lab): other.append(f'{label.strip(": ")}: {val}')
            continue
        f, kind = hit
        if kind == 'skip': continue
        if kind == 'date':
            m = re.search(r'(\d{1,2} \w{3} \d{4})', val)
            if m and not r.get('listed'): r['listed'] = parse_date(m.group(1))
            continue
        if kind in ('money', 'money_m', 'money_d'):
            if re.fullmatch(r'0\s*-\s*100,?000.*', val): continue
            rg = re.search(r'(\d[\d,]*\.?\d*)\s*(k|m)?\s*(?:-|–|to)\s*(\d[\d,]*\.?\d*)\s*(k|m)?', val, re.I)
            if rg:
                u = rg.group(2) or rg.group(4) or ''
                lo, hi = money(rg.group(1) + u)[0], money(rg.group(3) + (rg.group(4) or u))[0]
                v, note = ((lo + hi) // 2 if lo and hi else (lo or hi)), ''
                if lo and hi: r['notes'].append(f'{f} range midpoint')
            else:
                v, note = money(val)
            if v and kind == 'money_d': v *= 365; r['notes'].append(f'{f} daily ×365'); kind = 'money'
            if not v: other.append(f'{label}: {val}'); continue
            if kind == 'money_m' or re.search(r'per month|monthly|/month', val, re.I): v *= 12; r['notes'].append(f'{f} monthly ×12')
            if f == 'rev_rr':
                if not r.get('rev'): r['rev'] = v; r['notes'].append('revenue = run-rate sales')
                continue
            if f == 'ebitda':
                r['ebitda'] = v; continue
            if f in ('assets_val', 'inv_val'): r[f] = v; continue
            if f == 'costs_parts':
                r['_cparts'] = r.get('_cparts', 0) + v; continue
            if not r.get(f): r[f] = v
            elif f == 'price' and r.get(f) != v: r['notes'].append(f'page shows price {v:,}')
        elif kind == 'size':
            v = size_val(val)
            if v and not r.get('size'): r['size'] = v
        elif kind == 'year':
            m = re.search(r'(19[5-9]\d|20[0-2]\d)', val)
            if m and not r.get('est'): r['est'] = int(m.group(1))
            elif re.fullmatch(r'\d{1,2}(\s*years?)?', val.strip(), re.I) and not r.get('est'):
                r['est'] = 2026 - int(re.match(r'\d+', val.strip()).group(0)); r['notes'].append('year est. from years in business')
            elif not m: other.append(f'{label}: {val}')
        elif kind == 'count':
            if not r.get('staff'): r['staff'] = int(val) if val.isdigit() else val
        else:
            if f in ('deal_hint', 'sector_src', 'sub_hint', 'loc_hint', 'loc_hint2'):
                if f == 'loc_hint2':
                    r['landmark'] = val; continue
                if f == 'loc_hint':
                    if not r['loc'] or r['loc'].lower() in ('uae', 'dubai, uae', 'united arab emirates'): r['loc'] = val
                elif f == 'sub_hint':
                    if not r['sub']: r['sub'] = val
                    r['sector_src'] = (r['sector_src'] + ' ' + val).strip()
                else:
                    r[f] = (r.get(f, '') + ' ' + val).strip()
                continue
            r[f] = (r[f] + '; ' + val) if r.get(f) and val not in r[f] else (r.get(f) or val)
    if other: r['other'] = ' | '.join(other)[:1500]
    if r.get('_cparts') and not r.get('costs'): r['costs'] = r['_cparts']; r['notes'].append('operating costs = sum of monthly salary/utilities/accommodation/misc ×12')
    desc = clean_text(d.get('desc', ''), keep_nl=True)
    if len(desc) > len(r['desc'] or ''): r['desc'] = desc
    if d.get('more'): r['more'] = clean_text(d['more'])
    secs = d.get('sections') or {}
    if secs:
        r['more'] = clean_text(' '.join(secs.get(k, '') for k in ('Products & Services Overview', 'Assets Overview', 'Facilities Overview', 'Capitalization Overview')))
    if d.get('title') and (r['title'].endswith('…') or len(d['title']) > len(r['title']) + 5) and len(d['title']) < 160:
        r['title'] = re.sub(r'\s*[|–-]\s*(Ace Elites|Bizquartz|UAE Business For Sale).*$', '', d['title']).strip()
    if d.get('posted') and not r['listed']:
        try: r['listed'] = datetime.utcfromtimestamp(int(d['posted'])).date().isoformat()
        except Exception: pass
    if d.get('loc') and r['src'] == 'dubizzle':
        try: r['loc'] = json.loads(d['loc']).get('name', r['loc'])
        except Exception: pass

for r in rows:
    for f in TEXTF + ['other', 'more', 'ebitda', 'assets_val', 'inv_val', 'margin']: r.setdefault(f, '')
    r['has_detail'] = False
    apply_details(r)
print('with page details', sum(r['has_detail'] for r in rows), file=sys.stderr)

AI = {}
for fn in sorted(glob.glob(AI_DIR + 'out_*.jsonl')):
    for line in open(fn):
        line = line.strip()
        if not line: continue
        try:
            o = json.loads(line); AI[o['id']] = o
        except Exception: pass
print('AI results', len(AI), file=sys.stderr)
# ---------------- normalize ----------------
dropped = Counter()
clean = []
seen_url = set()
for r in rows:
    key = r['url'].split('#')[0].rstrip('/').lower()
    if key in seen_url: dropped['same URL twice'] += 1; continue
    seen_url.add(key)
    _t = clean_title(r['title'])
    r['title'] = _t if len(_t) >= 4 else clean_text(r['title']) or (r['desc'].split('.')[0][:90] if r['desc'] else '')
    if re.fullmatch(r'(a |the )?(running |profitable |established |urgent )*(business|company|shop|business opportunity|investment opportunity)?( for sale| available)?[!. ]*', r['title'], re.I) and r['desc']:
        first = re.split(r'(?<=[.!?])\s|\n', clean_text(r['desc']))[0]
        first = re.sub(r'^(a |an |the )?(very |highly )?(profitable |well[- ]established |established |running )*', '', first, flags=re.I)
        r['title'] = (first[:1].upper() + first[1:])[:90].rsplit(' ', 1)[0] if len(first) > 90 else first[:1].upper() + first[1:]
        r['notes'].append('title built from description (listing had a generic title)')
    r['desc'] = clean_text(r['desc'], keep_nl=True)
    blob = f"{r['title']} {r['loc']} {r['desc']}"
    loc_l = (r['loc'] or '').lower()
    if r.get('outside') or (re.search(NON_UAE, loc_l) and not re.search(r'uae|united arab emirates|dubai|abu dhabi|sharjah', loc_l)):
        dropped['outside UAE'] += 1; continue
    # AI-read figures (careful reading of the description) take priority over rule-based text extraction
    a = AI.get(r['url'])
    if a:
        used = []
        for k, f in (('revenue_aed_yr', 'rev'), ('net_profit_aed_yr', 'profit'), ('ebitda_aed_yr', 'ebitda'), ('operating_costs_aed_yr', 'costs'),
                     ('rent_aed_yr', 'rent'), ('size_sqft', 'size'), ('staff', 'staff'), ('year_est', 'est'), ('branches', 'branches')):
            v = a.get(k)
            if isinstance(v, str):
                try: v = float(v.replace(',', ''))
                except ValueError: v = None
            if v in (None, 0): continue
            v = int(v)
            if r.get(f) in (None, '', 0):
                r[f] = v; used.append(f)
        if used:
            r['notes'].append('AI read from description: ' + ', '.join(used) + (f" ({a['notes']})" if a.get('notes') else ''))
    # figures from text where structured ones are missing
    figs, tnotes = text_figures(r['title'] + '. ' + r['desc'] + ' ' + r.get('more', ''))
    for k in ('price', 'rev', 'profit', 'rent', 'costs', 'inv_val', 'size', 'est', 'staff', 'branches', 'seats', 'lease_until'):
        if r.get(k) in (None, '') and figs.get(k):
            r[k] = figs[k]
            if k in ('price', 'rev', 'profit', 'rent', 'costs'):
                r['notes'].append(f'{ {"price": "price", "rev": "revenue", "profit": "net profit/cash flow", "rent": "rent", "costs": "operating costs"}[k]} taken from description')
                r['notes'] += [n for n in tnotes if n.startswith(k + ':')]
    found = {}
    r['summary'] = summarize(r['desc'], found, r['title'])
    r['found'] = found
    # sanity
    if r['price'] and r['price'] < 10000: r['notes'].append(f"price {r['price']} looked wrong, removed"); r['price'] = None
    p = r['price']
    for f in ('rev', 'profit', 'costs', 'rent', 'ebitda'):
        v = r.get(f)
        if not isinstance(v, (int, float)) or not v: continue
        monthly_applied = any(re.search(rf'\b{f}\b.*monthly ×12', n) for n in r['notes'])
        if monthly_applied and p and ((f == 'profit' and v > 3 * p) or (f in ('rev', 'costs') and v > 60 * p) or (f == 'rent' and v > 2 * p)):
            r[f] = v = int(v / 12); r['notes'].append(f'{f}: monthly ×12 reverted (too large vs price)')
        if v > 5e9 or (p and v > 100 * p and v > 2e7) or (f in ('rev', 'rent') and v < 10000):
            r['notes'].append(f'{f} {v:,} looked wrong, removed'); r[f] = None
    if r.get('profit') and r.get('rev') and r['profit'] > r['rev'] and 'profit > revenue' not in ' '.join(r['notes']):
        r['notes'].append('profit > revenue in source, check')
    if r['profit'] and r['rev'] and r['profit'] > r['rev'] * 1.05: r['notes'].append('profit > revenue in source, check');
    if r['size'] and (r['size'] < 50 or r['size'] > 5_000_000): r['size'] = None
    if r['est'] and not (1950 <= r['est'] <= 2026): r['est'] = None
    if isinstance(r['staff'], str):
        m = re.match(r'^\s*(\d{1,4})\b(?!\s*-)', r['staff'])
        if m: r['staff'] = int(m.group(1))
    if isinstance(r['staff'], int) and r['staff'] > 5000: r['staff'] = None
    if len(r['summary']) > 700: r['summary'] = r['summary'][:697].rsplit(' ', 1)[0] + '…'
    r['emirate'] = emirate_of(r['title'], r['loc'], r['desc']) or ('Multiple' if r['loc'].count(',') >= 3 and r['src'] == 'uae.businessesforsale.com' else '')
    if not r['emirate']: r['emirate'] = 'UAE (unspecified)'
    area = r['loc']
    area = re.sub(r',?\s*(united arab emirates|uae)\s*$', '', area, flags=re.I).strip(' ,')
    area = ', '.join(dict.fromkeys(p.strip(' -') for p in re.split(r',| - ', area) if p.strip(' -') and p.strip().lower() not in (r['emirate'].lower(), 'uae', 'united arab emirates')))
    r['area'] = area
    if not r['area']: r['area'] = area_of(r['title'] + ' ' + r['desc']) or r['found'].get('area', '') or r.get('landmark', '')
    if not r['sub'] or r['sub'].lower() in ('other', 'others', 'service business', 'retail'):
        r['sub'] = sub_of(r['title']) or sub_of(r['found'].get('type', '')) or sub_of(r['desc'][:150]) or r['sub']
    r['sector'] = sector_of(r['title'], r['sector_src'] + ' ' + r['sub'], r['desc'][:300])
    if not r['profit'] and r.get('ebitda'): r['profit'] = r['ebitda']; r['notes'].append('profit = EBITDA')
    r['deal'] = deal_of(r['deal_hint'] + ' ' + (('partial ' + r['shares']) if r.get('shares') and r['shares'].strip() not in ('100%', '100') else ''), r['title'])
    if r['sector'] == 'Licences & Shell Companies' and r['deal'] == 'Business sale': r['deal'] = 'Licence / company'
    clean.append(r)
print('dropped', dict(dropped), file=sys.stderr)

# ---------------- dedupe ----------------
STOP = set('for sale in the a an and of with at to on uae dubai abu dhabi sharjah ajman rak business businesses available fully established '
           'profitable prime premium running opportunity urgent sell selling sale new well located location high highly great good best excellent '
           'rare unique turnkey ready operational operating company llc fzco fze'.split())
def norm(t):
    t = unicodedata.normalize('NFKD', t or '').lower().replace('café', 'cafe').replace('&', ' and ')
    return ' '.join(w for w in re.findall(r'[a-z0-9]+', t) if w not in STOP)
for i, r in enumerate(clean):
    r['i'] = i; r['nt'] = norm(r['title']); r['nd'] = norm(r['desc'][:300])

parent = list(range(len(clean)))
def find(a):
    while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
    return a
gsrc = {i: {r['src']} for i, r in enumerate(clean)}
def union(a, b):
    ra, rb = find(a), find(b)
    if ra == rb: return
    parent[ra] = rb; gsrc[rb] |= gsrc.pop(ra)
maybe = defaultdict(dict)

def close(p1, p2, tol=0.015):
    return p1 and p2 and abs(p1 - p2) <= tol * max(p1, p2)

def compatible(x, y):
    """Hard facts that must not contradict each other for a merge."""
    for f, tol in (('size', 0.08), ('rent', 0.05), ('rev', 0.05)):
        a, b = x.get(f), y.get(f)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a and b and abs(a - b) > tol * max(a, b): return False
    if x.get('est') and y.get('est') and x['est'] != y['est']: return False
    if x['area'] and y['area'] and fuzz.partial_ratio(x['area'].lower(), y['area'].lower()) < 70: return False
    if x['sub'] and y['sub'] and sub_of(x['sub'] + ' ' + x['title']) != sub_of(y['sub'] + ' ' + y['title']): return False
    return True
def group_ok(a, b):
    ga = [r for r in clean if find(r['i']) == find(a['i'])]; gb = [r for r in clean if find(r['i']) == find(b['i'])]
    if {r['src'] for r in ga} & {r['src'] for r in gb}: return False
    return all(compatible(p, q) for p in ga for q in gb)

by_price = defaultdict(list)
for r in clean:
    if r['price']: by_price[round(r['price'] / 5000)].append(r)   # 5k buckets
pairs = 0
keys = sorted(by_price)
for k in keys:
    grp = by_price[k] + by_price.get(k + 1, [])
    n0 = len(by_price[k])
    for a in range(n0):
        for b in range(a + 1, len(grp)):
            x, y = grp[a], grp[b]; pairs += 1
            if not close(x['price'], y['price']): continue
            if x['sector'] != y['sector']: continue
            em_known = x['emirate'] == y['emirate'] and x['emirate'] not in ('UAE (unspecified)', 'Multiple')
            em_soft = x['emirate'] == y['emirate'] or 'UAE (unspecified)' in (x['emirate'], y['emirate'])
            if not em_soft: continue
            ntx, nty = x['nt'].split(), y['nt'].split()
            sr = fuzz.token_sort_ratio(x['nt'], y['nt'])
            st_ = fuzz.token_set_ratio(x['nt'], y['nt'])
            ds = fuzz.token_sort_ratio(x['nd'], y['nd']) if len(x['nd']) > 60 and len(y['nd']) > 60 else 0
            if x['src'] != y['src'] and em_known and compatible(x, y) and min(len(ntx), len(nty)) >= 2 and (sr >= 85 or (sr >= 65 and ds >= 75) or ds >= 88):
                if group_ok(x, y): union(x['i'], y['i']); continue
            if x['src'] == y['src'] and sr >= 95 and ds >= 90 and x['emirate'] == y['emirate'] and compatible(x, y) and not (x['ref'] and y['ref'] and x['ref'] != y['ref']):
                union(x['i'], y['i']); continue
            area_clash = x['area'] and y['area'] and fuzz.partial_ratio(x['area'].lower(), y['area'].lower()) < 70
            if not area_clash and x['emirate'] == y['emirate'] and ((sr >= 72 and min(len(ntx), len(nty)) >= 2) or ds >= 80):
                why = 'same price, ' + ('similar title' if sr >= 72 else 'similar description')
                maybe[x['i']][y['i']] = why; maybe[y['i']][x['i']] = why
# same title, different or missing price -> flag only
by_nt = defaultdict(list)
for r in clean:
    if len(r['nt'].split()) >= 3: by_nt[r['nt']].append(r)
for k, grp in by_nt.items():
    if len(grp) > 6: continue  # generic titles like "restaurant for sale" are not evidence
    for a in range(len(grp)):
        for b in range(a + 1, len(grp)):
            x, y = grp[a], grp[b]
            if find(x['i']) == find(y['i']) or x['emirate'] != y['emirate']: continue
            why = 'same title' + (', different price' if x['price'] and y['price'] and not close(x['price'], y['price']) else '')
            maybe[x['i']][y['i']] = why; maybe[y['i']][x['i']] = why

# ---- review flagged pairs with full descriptions
fulld = {r['i']: norm(r['desc'][:1500]) for r in clean}
review_stats = Counter()
for i in list(maybe):
    for j in list(maybe[i]):
        if j < i or j not in maybe[i]: continue
        x, y = clean[i], clean[j]
        if find(i) == find(j): maybe[i].pop(j, None); maybe[j].pop(i, None); continue
        dsim = fuzz.token_sort_ratio(fulld[i], fulld[j]) if len(fulld[i]) > 80 and len(fulld[j]) > 80 else None
        clash = not compatible(x, y)
        if clash or (dsim is not None and dsim < 55):
            maybe[i].pop(j, None); maybe[j].pop(i, None); review_stats['cleared'] += 1; continue
        if dsim is not None and dsim >= 85 and close(x['price'], y['price']):
            if x['src'] != y['src'] and group_ok(x, y):
                union(i, j); maybe[i].pop(j, None); maybe[j].pop(i, None); review_stats['merged'] += 1; continue
            if x['src'] == y['src'] and x['emirate'] == y['emirate']:
                union(i, j); maybe[i].pop(j, None); maybe[j].pop(i, None); review_stats['merged repost'] += 1; continue
        review_stats['still unclear'] += 1
print('dup review', dict(review_stats), file=sys.stderr)

groups = defaultdict(list)
for r in clean: groups[find(r['i'])].append(r)
RANK = ['businessesforsale.ae', 'bizquartz', 'sellanybiz', 'bxb.ae', 'uae.businessesforsale.com', 'smergers', 'tobuz', 'uaebusinessforsale.ae', 'aceelites', 'se2invest.ae', 'dubizzle']
FIELDS = ('costs', 'price', 'rev', 'profit', 'ebitda', 'margin', 'rent', 'size', 'est', 'staff', 'branches', 'seats', 'lease_until', 'assets_val', 'inv_val', 'real_estate', 'lease_terms', 'management', 'reason', 'hours', 'relocatable', 'support', 'expansion', 'competition', 'premises', 'shares', 'legal', 'listed_by', 'franchise', 'capacity', 'growth', 'fin_by_year', 'readiness', 'assets_incl', 'other', 'summary', 'desc', 'area', 'ref', 'sub', 'listed')
def score(r): return sum(1 for f in FIELDS if r.get(f)) - RANK.index(r['src']) * 0.01
out, rep = [], {}
for g in groups.values():
    g.sort(key=score, reverse=True)
    m = dict(g[0]); m['notes'] = list(m['notes'])
    for o in g[1:]:
        for f in FIELDS:
            if not m.get(f) and o.get(f):
                m[f] = o[f]
                if f in ('price', 'rev', 'profit', 'rent'): m['notes'].append(f'{f} from {o["src"]}')
        if o['listed'] and m['listed'] and o['listed'] < m['listed']: m['listed'] = o['listed']  # earliest date seen
    m['sources'] = ', '.join(dict.fromkeys(o['src'] for o in g))
    m['also'] = ' | '.join(o['url'] for o in g[1:])
    m['also_src'] = [o['src'] for o in g[1:]]
    m['members'] = {o['i'] for o in g}
    for o in g: rep[o['i']] = m
    out.append(m)
for m in out:
    cands = {}
    for i in m['members']:
        for j, why in maybe[i].items():
            if j not in m['members']: cands[rep[j]['url']] = why
    m['maybe'] = ' | '.join(f'{u} ({w})' for u, w in list(cands.items())[:4])

ai = []
for r in out:
    txt = (r['desc'] or '') + ('\n' + r['more'] if r.get('more') else '')
    if len(txt) >= 200 and (not r.get('rev') or not r.get('profit')):
        ai.append({'id': r['url'], 'title': r['title'], 'asking_price_aed': r['price'], 'text': txt[:3000]})
json.dump(ai, open(OUT_DIR + 'ai_input.json', 'w'))

# ---------------- weekly history (first seen / last seen / price changes) ----------------
from datetime import date as _d
TODAY = os.environ.get('RUN_DATE', _d.today().isoformat())
state = json.load(open(STATE)) if STATE and os.path.exists(STATE) else {}
BASELINE = min([v['first_seen'] for v in state.values()] or [TODAY])
seen_now = set()
def canon(u):   # dubizzle re-posts an ad under a new dated URL but keeps its id (the hex after '---')
    u = re.sub(r'^https://\w+\.dubizzle\.com/.*---([0-9a-f]{32})/?$', r'dubizzle:\1', u)
    return re.sub(r'(se2invest\.ae/business/\d+)/.*', r'\1', u)
CANON = {canon(u): u for u in state}
for r in out:
    urls = [CANON.get(canon(u), u) for u in [r['url']] + [u for u in r['also'].split(' | ') if u]]
    prev = next((state[u] for u in urls if u in state), None)
    r['first_seen'] = prev['first_seen'] if prev else TODAY
    r['status'] = 'New this week' if (not prev and TODAY != BASELINE) else 'Active'
    if prev and prev.get('price') and r['price'] and abs(prev['price'] - r['price']) > 0.05 * prev['price']:  # moves under 5% are the sites' own currency conversion
        r['price_change'] = f"{prev['price']:,} → {r['price']:,} ({TODAY})"
    else:
        r['price_change'] = prev.get('price_change', '') if prev else ''
    keep_price = prev['price'] if prev and prev.get('price') and r['price'] and not r['price_change'].endswith(f'({TODAY})') else r['price']
    for u in urls:
        state[u] = {'first_seen': r['first_seen'], 'last_seen': TODAY, 'price': keep_price, 'price_change': r['price_change'], 'title': r['title']}
        seen_now.add(u)
removed = [dict(title=v.get('title', ''), url=u, first_seen=v['first_seen'], last_seen=v['last_seen'], price=v.get('price'))
           for u, v in state.items() if u not in seen_now and not v.get('gone')]
for u, v in state.items():
    if u not in seen_now and not v.get('gone'): v['gone'] = TODAY
if STATE: json.dump(state, open(STATE, 'w'))
json.dump(removed, open(OUT_DIR + 'removed_this_week.json', 'w'))

SRC_FILE = {'businessesforsale.ae': 'bfs_scrape_0_businessesforsale_ae.json', 'uae.businessesforsale.com': 'bfs_scrape_1_businessesforsale.json',
            'dubizzle': 'bfs_scrape_2_dubizzle.json', 'bxb.ae': 'bfs_scrape_3_bxb.json', 'tobuz': 'bfs_scrape_4_tobuz.json',
            'uaebusinessforsale.ae': 'bfs_scrape_5_uaebusinessforsale.json', 'aceelites': 'bfs_scrape_6_aceelites_v2.json',
            'smergers': 'bfs_scrape_7_smergers.json', 'bizquartz': 'bfs_scrape_8_bizquartz.json', 'sellanybiz': 'bfs_scrape_9_sellanybiz_v2.json',
            'se2invest.ae': 'bfs_scrape_10_se2invest.json'}
REFRESHED = json.load(open(D + 'refreshed.json')) if os.path.exists(D + 'refreshed.json') else {}
out.sort(key=lambda r: (r['listed'] or '0000', r['price'] or 0), reverse=True)
def rng(v):
    """'5 - 10' -> (5, 10); 7 -> (7, 7); '1-5 year(s)' -> (1, 5); '20 - 30 %' -> (20, 30)."""
    if v in (None, ''): return (None, None)
    if isinstance(v, (int, float)): return (v, v)
    t = str(v).replace(',', '')
    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)', t)
    if m: return (float(m.group(1)), float(m.group(2)))
    m = re.search(r'(\d+(?:\.\d+)?)\s*\+', t)
    if m: return (float(m.group(1)), None)
    m = re.search(r'(?:less than|under|<)\s*(\d+(?:\.\d+)?)', t, re.I)
    if m: return (0, float(m.group(1)))
    m = re.search(r'(\d+(?:\.\d+)?)', t)
    if m: return (float(m.group(1)), float(m.group(1)))
    return (None, None)
def num_or_none(x):
    return None if x is None else (int(x) if float(x).is_integer() else x)

KEYF = ('price', 'rev', 'profit', 'rent', 'size', 'est', 'staff', 'area', 'reason', 'summary')
for r in out:
    r['staff_lo'], r['staff_hi'] = map(num_or_none, rng(r.get('staff')))
    r['yt_lo'], r['yt_hi'] = map(num_or_none, rng(r.get('years_trading')))
    lo, hi = rng(r.get('margin'))
    r['m_lo'] = lo / 100 if lo is not None else None
    r['m_hi'] = hi / 100 if hi is not None else None
    r['complete'] = sum(1 for f in KEYF if r.get(f) and (f != 'summary' or len(r['summary']) > 120))
    for src in [r['src']] + r.get('also_src', []):
        f = SRC_FILE.get(src)
        when = REFRESHED.get(f) if f else None
        if f and when and when < TODAY:
            r['notes'].append(f'{src} not refreshed since {when}: the site blocks automated access from the cloud')
    r['notes_s'] = '; '.join(dict.fromkeys(n for n in r['notes'] if n))
    if r.get('more') and len(r['more']) > 1500: r['more'] = r['more'][:1497].rsplit(' ', 1)[0] + '…'

COLS = [('Business', 'title'), ('Sector', 'sector'), ('Sub-sector', 'sub'), ('Emirate', 'emirate'), ('Area', 'area'), ('Deal type', 'deal'),
        ('Asking price (AED)', 'price'), ('Revenue (AED/yr)', 'rev'), ('Net profit / cash flow (AED/yr)', 'profit'), ('EBITDA (AED/yr)', 'ebitda'),
        ('Price ÷ revenue (x)', '=PR'), ('Price ÷ profit (years)', '=PP'), ('Net margin', '=NM'), ('Rent ÷ revenue', '=RR'),
        ('Stated margin low', 'm_lo'), ('Stated margin high', 'm_hi'), ('Operating costs (AED/yr)', 'costs'), ('Annual rent (AED)', 'rent'),
        ('Size (sq ft)', 'size'), ('Year est.', 'est'), ('Years trading low', 'yt_lo'), ('Years trading high', 'yt_hi'),
        ('Staff low', 'staff_lo'), ('Staff high', 'staff_hi'), ('Branches', 'branches'), ('Seats', 'seats'), ('Capacity', 'capacity'),
        ('Listing date', 'listed'), ('First seen', 'first_seen'), ('Status', 'status'), ('Price change', 'price_change'), ('Completeness (/10)', 'complete'), ('Summary', 'summary'), ('Reason for sale', 'reason'),
        ('Management', 'management'), ('Trading hours', 'hours'), ('Premises / lease', 'real_estate'), ('Lease terms', 'lease_terms'), ('Lease until', 'lease_until'),
        ('Assets value (AED)', 'assets_val'), ('Inventory value (AED)', 'inv_val'), ('Included in sale', 'assets_incl'), ('Facilities & features', 'premises'),
        ('Relocatable', 'relocatable'), ('Support & training', 'support'), ('Expansion potential', 'expansion'), ('Competition / market', 'competition'),
        ('Shares for sale', 'shares'), ('Licence / legal entity', 'legal'), ('Franchise terms', 'franchise'), ('Financials by year', 'fin_by_year'),
        ('Growth opportunities', 'growth'), ('Exit readiness (/100)', 'readiness'), ('Listed by', 'listed_by'), ('Listing rating', 'rating'),
        ('Other details', 'other'), ('More information', 'more'), ('Source', 'sources'), ('Listing ref', 'ref'), ('Listing URL', 'url'),
        ('Also listed at', 'also'), ('Possible duplicate of', 'maybe'), ('Data notes', 'notes_s')]
from openpyxl import Workbook
from openpyxl.utils import get_column_letter as L
from datetime import date as _date
col = {k: L(n + 1) for n, (_, k) in enumerate(COLS)}
P, R, PF, RT = col['price'], col['rev'], col['profit'], col['rent']
F = {'=PR': f'=IF(AND(N({P}{{r}})>0,N({R}{{r}})>0),{P}{{r}}/{R}{{r}},"")',
     '=PP': f'=IF(AND(N({P}{{r}})>0,N({PF}{{r}})>0),{P}{{r}}/{PF}{{r}},"")',
     '=NM': f'=IF(AND(N({R}{{r}})>0,N({PF}{{r}})<>0),{PF}{{r}}/{R}{{r}},"")',
     '=RR': f'=IF(AND(N({R}{{r}})>0,N({RT}{{r}})>0),{RT}{{r}}/{R}{{r}},"")'}
wb = Workbook(); ws = wb.active; ws.title = 'All listings (clean)'
ws.append([c for c, _ in COLS])
for n, r in enumerate(out, start=2):
    row = []
    for _, k in COLS:
        if k in F: row.append(F[k].format(r=n)); continue
        v = r.get(k)
        if k in ('listed', 'first_seen') and v:
            try: v = _date.fromisoformat(v)
            except ValueError: pass
        if v in (None, False, ''): v = None
        if isinstance(v, str):
            v = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', v)[:32000]
        row.append(v)
    ws.append(row)
fmt = {'price': '#,##0', 'rev': '#,##0', 'profit': '#,##0', 'ebitda': '#,##0', 'costs': '#,##0', 'rent': '#,##0', 'size': '#,##0',
       'assets_val': '#,##0', 'inv_val': '#,##0', '=PR': '0.0"x"', '=PP': '0.0', '=NM': '0%', '=RR': '0%', 'm_lo': '0%', 'm_hi': '0%', 'listed': 'yyyy-mm-dd', 'first_seen': 'yyyy-mm-dd'}
for k, f in fmt.items():
    for c in ws[col[k]][1:]: c.number_format = f
wb.save(OUT_DIR + 'clean_listings.xlsx')
print('rows', len(out), 'merged', sum(1 for r in out if r['also']), 'flagged', sum(1 for r in out if r['maybe']), 'pairs', pairs, file=sys.stderr)
print('sector', Counter(r['sector'] for r in out).most_common(), file=sys.stderr)
print('emirate', Counter(r['emirate'] for r in out).most_common(), file=sys.stderr)
print('deal', Counter(r['deal'] for r in out).most_common(), file=sys.stderr)
print('filled', {k: sum(1 for r in out if r.get(k)) for _, k in COLS if not k.startswith('=')}, file=sys.stderr)
