"""Match tracker rows to Dubai Land Department (DLD) project names.

A DLD project is one tower, phase or cluster ("Palm Beach Towers - 2", "The Valley - Nima"). Portals write the same
places differently, so this compares name words, insists that numbers agree, and takes fixed answers from
dld_names.json first ({"<building or project as on the portal>": "<DLD name>" or null for "has no match"}).
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = {"the", "at", "by", "in", "on", "of", "and", "phase", "building", "tower", "towers", "block", "residences", "residence", "dubai",
        "valley", "emaar", "damac", "hills", "sobha", "hartland", "arabian", "ranches", "lll", "iii", "riverside", "development",
        "properties", "aldar", "meraas", "nakheel", "ellington", "mgs", "imtiaz", "karma", "kasco", "select", "group", "lagoons"}
COMMON = {"one", "park", "bay", "view", "views", "golf", "city", "house", "garden", "gardens", "central", "north", "south", "east", "west"}
ROMAN = {"i": "1", "ii": "2", "ll": "2", "iv": "4", "v": "5", "vi": "6"}


def words(s, keep_all=False):
    w = [ROMAN.get(x, x) for x in re.findall(r"[a-z]+|\d+", str(s or "").lower())]
    names = {x for x in w if not x.isdigit() and len(x) > 1 and (keep_all or x not in STOP)}
    return names, {str(int(x)) for x in w if x.isdigit()}


def read_saved(path):
    """A browser result saved to disk: the tool's own [{type,text}] file, or the plain JSON value."""
    raw = open(path).read()
    try:
        d = json.loads(raw)
    except ValueError:
        d = raw
    if isinstance(d, list) and d and isinstance(d[0], dict) and "text" in d[0] and "type" in d[0]:
        d = d[0]["text"]
    if isinstance(d, str):
        d = json.JSONDecoder().raw_decode(d.lstrip())[0]     # the tool adds "(captured at origin ...)" after the value
    if isinstance(d, dict) and "pad" in d and "value" in d:       # padded so that the harness would save it
        d = d["value"]
    return d


def load_projects(path):
    """Rows "slug|name|area|median AED per sqft|sales" -> list of dicts."""
    out = []
    for line in read_saved(path).split("\n"):
        f = line.split("|")              # a name may hold a "|" itself
        slug, name, area, med, n = f[0], "|".join(f[1:-3]), f[-3], f[-2], f[-1]
        out.append({"slug": slug, "name": name, "area": area, "med": int(med) or None, "n": int(n)})
    return out


class Matcher:
    def __init__(self, projects):
        self.projects = projects
        self.by_name = {p["name"].lower(): p for p in projects}
        self.fixed = json.load(open(os.path.join(HERE, "dld_names.json")))

    def one(self, text, context):
        """The DLD project with the same name words and numbers, or None. A wrong sold price is worse than a blank, so
        near misses are left out: name them in dld_names.json. Ties go to the one sharing more words with the context."""
        names, nums = words(text)
        plain = names - COMMON
        full = words(text, True)
        ctx = words(context, True)[0]
        hits = []
        for p in self.projects:
            label = re.sub(r"\(\d+\)", " ", p["name"])        # "DAMAC Hills (2) - Violet 4": the 2 is the community
            pn, pd = words(label)
            same_number = nums == pd or (nums, pd) in (({"1"}, set()), (set(), {"1"}))
            if not same_number:
                continue
            if words(label, True) == full:
                hits.append((3, p))
            elif plain and names == pn:
                overlap = len(ctx & words(label + " " + p["area"], True)[0]) / 100
                hits.append((1 + overlap + (nums == pd) * 0.5, p))
        if not hits:
            return None
        hits.sort(key=lambda h: -h[0])
        return None if len(hits) > 1 and hits[0][0] == hits[1][0] else hits[0][1]

    def find(self, project, building, community=""):
        for t in (building, project):
            if t in self.fixed:
                return self.by_name.get(str(self.fixed[t]).lower()) if self.fixed[t] else None
        context = " ".join([str(project), str(building), str(community)])
        for t in (building, re.sub(r"\s+(tower|building)?\s*[A-H\d]+$", "", str(building), flags=re.I), project):
            p = self.one(t, context)
            if p:
                return p
        return None
