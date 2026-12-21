// Bayut collector for the Dubai handover resale tracker.
// Runs in the Claude desktop app's built-in browser pane, on any https://www.bayut.com page. Open
// https://www.bayut.com/for-sale/property/dubai/ first: the first load answers 503 while Bayut's bot check runs, then
// the page loads by itself. If it shows a human check instead, stop: do not try to get past it.
//   javascript_tool: this whole file, then  __start('bayut', () => __bayutRun())  then  await __wait('bayut')
//   (repeat until it returns the summary; about 15-20 minutes, ~1,700 search pages)
//   __bayutPart('shortlist', 0, 50), (…, 50, 50), …  -> rows in the Sheet's Shortlist order A:W, then score, then "Bayut"
// Read-only: public search pages and the JSON state embedded in them. No sign-in, no downloads, no contact.
// Dubizzle has no collector on purpose: it is the same group as Bayut, ~87% of its off-plan resale ads are the same
// ads (same external id), and reading it page after page brings up an hCaptcha.
(() => {
  const SQM = 10.7639;
  const NOW = Date.now() / 1000;
  const HANDOVER_MIN = Date.UTC(2026, 0, 1) / 1000;                 // same window as the Property Finder pull:
  const HANDOVER_MAX = Date.UTC(2027, 8, 30, 23, 59) / 1000;      // projects due Jan 2026 to Sep 2027
  const RECENT_MIN = NOW - 183 * 86400;                              // handed over in last ~6 months
  const BONUS_BY = Date.UTC(2027, 5, 30, 23, 59) / 1000;             // handover by Jun 2027 -> +1
  const TOP_DEV = /emaar|meraas|nakheel|dubai properties|sobha|aldar|ellington|omniyat|dubai holding|select group|wasl/i; // same list as pf_collect.js
  const WORDING = [ // same labels as pf_collect.js; Bayut search results carry the ad title only
    [/below\s*(the\s*)?(op|o\.p|original|purchase|launch)\s*(price)?|less than (op|original)|under op/i, 'below op'],
    [/urgent/i, 'urgent'], [/motivated/i, 'motivated'], [/distress/i, 'distress'],
    [/below\s*(the\s*)?market/i, 'below market'], [/must sell|need(s)? to sell|quick sale|priced to sell/i, 'must sell'],
  ];
  const TYPES = new Set(['Apartment', 'Townhouse', 'Villa', 'Penthouse']);

  // Pulls the JSON state Bayut embeds in every search page.
  async function getState(url) {
    const h = await (await fetch(url)).text();
    const key = '"__STRAT_SERVER_STATE__", ';
    const start = h.indexOf(key);
    if (start < 0) throw new Error('no state (bot check?) ' + url);
    let i = start + key.length, d = 0, inS = false, esc = false;
    const s0 = i;
    for (; i < h.length; i++) {
      const c = h[i];
      if (inS) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') inS = false; continue; }
      if (c === '"') inS = true; else if (c === '{') d++; else if (c === '}') { d--; if (d === 0) break; }
    }
    return JSON.parse(h.slice(s0, i + 1)).value.algolia.content;
  }

  const compact = h => ({
    id: h.externalID, t: h.title || '', p: h.price, r: h.rooms, sqft: h.area ? Math.round(h.area * SQM) : null,
    cat: (h.category[1] || {}).nameSingular, locs: h.location.map(l => l.name).slice(2),
    dev: h.project && h.project.agency && h.project.agency.name,
    cd: h.completionDetails && h.completionDetails.completionDate,
    ag: h.agency && h.agency.name, agent: h.contactName,
    ph: h.phoneNumber && (h.phoneNumber.phone || (h.phoneNumber.phoneNumbers || [])[0]),
    slug: h.slug, cr: h.createdAt,
  });

  async function pullAll(base, query, store, conc = 4) {
    const first = await getState(base + query);
    first.hits.forEach(h => (store[h.externalID] = compact(h)));
    const pages = [];
    for (let p = 2; p <= first.nbPages; p++) pages.push(p);
    let errors = 0;
    while (pages.length) {
      const batch = pages.splice(0, conc);
      await Promise.all(batch.map(async p => {
        try { (await getState(base + 'page-' + p + '/' + query)).hits.forEach(h => (store[h.externalID] = compact(h))); }
        catch (e) { errors++; }
      }));
      await new Promise(r => setTimeout(r, 300));
    }
    return { nbHits: first.nbHits, pages: first.nbPages, errors };
  }

  const median = a => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const ym = t => new Date(t * 1000).toISOString().slice(0, 7);
  const ymd = t => new Date(t * 1000).toISOString().slice(0, 10);
  const wording = t => WORDING.filter(([re]) => re.test(t)).map(([, label]) => label).join(', ');

  window.__bayutRun = async function ({ skipComps = false } = {}) {
    const offplan = {}, ready = skipComps && window.__bayutReady ? window.__bayutReady : {};
    // Bayut stops paging deep into a search, so each search is split into price bands of a few thousand ads.
    const bands = edges => edges.slice(0, -1).map((lo, i) => [lo, edges[i + 1]]);
    const a = [], b = [];
    // 1. Off-plan resale, 2-4 bed, AED 1.5-8M, Dubai.
    for (const [lo, hi] of bands([1500000, 2000000, 2500000, 3000000, 4000000, 5500000, 8000000]))
      a.push(await pullAll('/for-sale/off-plan/2,3,4-bedroom-property/dubai/', `?price_min=${lo}&price_max=${hi}&sale_type=resale`, offplan));
    // 2. Ready 2-4 bed, AED 1-12M: finished-unit comparables, and units handed over in the last 6 months.
    if (!Object.keys(ready).length)
      for (const [lo, hi] of bands([1000000, 1500000, 2000000, 2500000, 3000000, 4000000, 5500000, 8000000, 12000000]))
        b.push(await pullAll('/for-sale/2,3,4-bedroom-property/dubai/', `?price_min=${lo}&price_max=${hi}&completion_status=ready`, ready));
    window.__bayutReady = ready;

    // Finished medians by community + type + beds, from ready listings.
    const comps = {};
    for (const r of Object.values(ready)) {
      if (!r.sqft || !r.p || !TYPES.has(r.cat) || !r.locs[0]) continue;
      const k = [r.locs[0], r.cat, r.r].join('|');
      (comps[k] = comps[k] || []).push(r.p / r.sqft);
    }
    const compStat = {};
    for (const [k, v] of Object.entries(comps)) compStat[k] = { med: median(v), n: v.length };

    const cand = [];
    const consider = (r, isReady) => {
      if (!TYPES.has(r.cat) || r.r < 2 || r.r > 4 || r.p < 1500000 || r.p > 8000000 || !r.sqft) return;
      if (isReady) { if (!r.cd || r.cd < RECENT_MIN || r.cd > NOW) return; }
      else if (!r.cd || r.cd < HANDOVER_MIN || r.cd > HANDOVER_MAX) return;
      const k = [r.locs[0], r.cat, r.r].join('|');
      const cs = compStat[k];
      const psf = r.p / r.sqft;
      const disc = cs && cs.n >= 5 ? 1 - psf / cs.med : null;
      const w = wording(r.t);
      if (!w && !(disc !== null && disc >= 0.15)) return;
      const score = (w ? 2 : 0) + (disc && disc > 0 ? 4 * Math.min(1, disc / 0.4) : 0) + (TOP_DEV.test(r.dev || '') ? 1.5 : 0) + (r.cd <= BONUS_BY ? 1 : 0);
      cand.push({ r, psf, cs, disc, w, score, isReady });
    };
    Object.values(offplan).forEach(r => consider(r, false));
    Object.values(ready).forEach(r => consider(r, true));

    // Same unit listed by several agents: building + beds + type + size within 10 sqft. Keep the cheapest.
    cand.sort((x, y) => x.r.p - y.r.p);
    const kept = [];
    for (const c of cand) {
      const bld = c.r.locs[c.r.locs.length - 1];
      const twin = kept.find(k => k.r.locs[k.r.locs.length - 1] === bld && k.r.r === c.r.r && k.r.cat === c.r.cat && Math.abs(k.r.sqft - c.r.sqft) <= 10);
      if (twin) twin.others = (twin.others || 0) + 1; else kept.push(c);
    }
    kept.sort((x, y) => y.score - x.score);
    window.__bayutRows = kept.map((c, i) => {
      const r = c.r, L = r.locs;
      return [
        i + 1, L[1] || L[0], 'https://www.bayut.com/property/details-' + r.id + '.html', r.dev || '',
        ym(r.cd), r.cd <= NOW ? 'handed over' : 'building', L[0] || '', L[L.length - 1] || '', r.cat, r.r, r.sqft, r.p,
        Math.round(c.psf), c.cs ? Math.round(c.cs.med) : null, c.cs ? c.cs.n : 0,
        c.disc !== null ? Math.round(c.disc * 100) / 100 : null, c.w, "'" + ymd(r.cr), r.ag || '', r.agent || '', c.others || 0,
        r.ph ? "'" + r.ph : '', '', Math.round(c.score * 10) / 10, 'Bayut',
      ];
    });
    return { offplan: a, ready: b, offplanUnique: Object.keys(offplan).length, readyUnique: Object.keys(ready).length, candidates: cand.length, rows: kept.length };
  };

  window.__bayutPart = (name = 'shortlist', from = 0, n = 50) =>
    name === 'shortlist' && window.__bayutRows ? window.__bayutRows.slice(from, from + n) : 'no result: run __bayutRun first';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  window.__jobs = window.__jobs || {};
  window.__start = window.__start || ((name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; });
  window.__wait = window.__wait || (async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: call __wait again'; });
  return 'ready: __bayutRun, __bayutPart';
})();
