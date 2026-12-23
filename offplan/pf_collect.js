// Property Finder: distressed off-plan resales near handover, Dubai. Runs in the Claude desktop app's
// built-in browser pane, on any www.propertyfinder.ae page. Reads public search pages only. No downloads,
// no sign-in, nothing saved on the Mac. Builds the three tabs of the "Dubai handover resale tracker" Sheet.
//
//   __start('pf', () => __pfRun())   then  await __wait('pf')  (repeat until it returns the summary)
//   __pfPart('shortlist', 0, 50)     -> rows 1-50 of the shortlist, in the Sheet's column order (also projects, agencies)
//   __pfRun({maxProjects: 5})        -> quick test on 5 projects
(() => {
  const CFG = {
    minPrice: 1500000, maxPrice: 8000000, beds: [2, 3, 4], types: ['Apartment', 'Townhouse', 'Villa'],
    handedOverMonths: 6,          // handed over in the last 6 months ...
    dueBy: '2027-09-30',          // ... or due by this date
    minDiscount: 0.15, minComps: 5, top: 150, maxListingPages: 20, compPages: 12, pause: 350,
  };
  const TOP_DEV = /emaar|meraas|nakheel|dubai properties|sobha|aldar|ellington|omniyat|dubai holding|select group|wasl/i;
  const WORDING = [
    ['below op', /below\s*(the\s*)?(op|o\.p|original|purchase|launch)\s*(price)?|less than (op|original)|under op/i],
    ['urgent', /urgent/i], ['motivated', /motivated/i], ['distress', /distress/i],
    ['below market', /below\s*(the\s*)?market/i], ['must sell', /must sell|need(s)? to sell|quick sale|priced to sell/i],
  ];
  const BASE = 'https://www.propertyfinder.ae';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const nd = html => { const m = html && html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/); try { return m ? JSON.parse(m[1]).props.pageProps : null; } catch (e) { return null; } };
  const get = async u => {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(u, {credentials: 'include'});
        if (r.status === 429 || r.status === 503) { await sleep(5000 * (t + 1)); continue; }
        if (r.status !== 200) return null;
        const p = nd(await r.text()); await sleep(CFG.pause); return p;
      } catch (e) { await sleep(2000 * (t + 1)); }
    }
    return null;
  };
  const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const ym = d => (d || '').slice(0, 7);
  const today = new Date().toISOString().slice(0, 10);
  const from = (() => { const d = new Date(); d.setMonth(d.getMonth() - CFG.handedOverMonths); return d.toISOString().slice(0, 10); })();
  const searchUrl = (loc, page, extra = '') => `${BASE}/en/search?c=1&l=${loc}&fu=0&ob=mr${CFG.beds.map(b => '&bdr[]=' + b).join('')}${extra}&page=${page}`;
  const row = p => {
    const tree = p.location_tree || [], comm = tree.find(x => x.type === 'COMMUNITY') || {};
    const size = (p.size || {}).value || null, price = (p.price || {}).value || null, b = p.broker || {};
    const text = (p.title || '') + ' ' + (p.description || '');
    return {
      id: p.id, u: p.share_url, type: p.property_type, beds: +p.bedrooms || null, size, price, ppsf: size && price ? price / size : null,
      cs: p.completion_status, commId: comm.id, comm: comm.name || '', building: (p.location || {}).name || '', path: (p.location || {}).path || '',
      wording: WORDING.filter(([, re]) => re.test(text)).map(([w]) => w).join(', '), listed: (p.listed_date || '').slice(0, 10),
      agency: b.name || '', agencySlug: b.slug || '', phone: b.phone || '', email: b.email || '', agent: (p.agent || {}).name || '',
    };
  };

  window.__pfRun = async (opt = {}) => {
    const log = [], t0 = Date.now();
    // 1. Dubai projects due in the window
    const projects = [];
    for (let pg = 1; pg <= 120; pg++) {
      const p = await get(`${BASE}/en/new-projects/lp/dubai?page=${pg}`);
      const items = p && p.searchResult && p.searchResult.data && p.searchResult.data.projects;
      if (!items) { if (pg === 1) return {error: 'new-projects page not readable (check, block or sign-in?)'}; break; }
      if (!items.length) break;
      for (const x of items) projects.push(x);
      const tot = ((p.searchResult.meta || {}).pagination || {}).total; if (tot && pg >= tot) break;
    }
    const seenLoc = new Set();
    // A project filed under a whole community ("Dubai,Haven By Aldar") can't be told apart from its neighbours: skip it.
    const due = projects.filter(x => x.deliveryDate && x.deliveryDate.slice(0, 10) >= from && x.deliveryDate.slice(0, 10) <= CFG.dueBy && x.location && x.location.id);
    const broad = due.filter(x => (x.location.fullName || '').split(',').length < 3).length;
    let inWin = due.filter(x => (x.location.fullName || '').split(',').length >= 3)
      .filter(x => !seenLoc.has(x.location.id) && seenLoc.add(x.location.id))
      .map(x => ({title: x.title, dev: (x.developer || {}).name || '', delivery: x.deliveryDate.slice(0, 10), phase: x.constructionPhase,
                  locId: x.location.id, comm: ((x.location.fullName || '').split(',')[1] || '').trim(), url: BASE + x.shareUrl}));
    if (opt.maxProjects) inWin = inWin.slice(0, opt.maxProjects);
    log.push(`projects: ${projects.length} in Dubai, ${due.length} due ${from} to ${CFG.dueBy}, ${broad} skipped (filed under a whole community), ${inWin.length} read`);

    // 2. resale listings in those projects
    const byId = new Map();
    for (const pr of inWin) {
      window.__pfProg = 'listings ' + inWin.indexOf(pr) + '/' + inWin.length;
      for (let pg = 1; pg <= CFG.maxListingPages; pg++) {
        const p = await get(searchUrl(pr.locId, pg, `&pf=${CFG.minPrice}&pt=${CFG.maxPrice}`));
        const sr = p && p.searchResult; if (!sr) { if (pg === 1) pr.unread = true; break; }
        const L = (sr.listings || []).filter(l => l.property).map(l => row(l.property))
          .filter(r => CFG.types.includes(r.type) && r.price >= CFG.minPrice && r.price <= CFG.maxPrice && CFG.beds.includes(r.beds));
        for (const r of L) {   // a listing can sit in two projects (a tower inside a sub-community): keep the deeper one
          const depth = x => r.path.split('.').indexOf(String(x.locId));
          const had = byId.get(r.id);
          if (had && depth(had.project) >= depth(pr)) continue;
          r.project = pr; byId.set(r.id, r);
        }
        if (pg >= ((sr.meta || {}).page_count || 1)) break;
      }
    }
    const listings = [...byId.values()];
    log.push(`resale listings in window: ${listings.length}; projects not readable: ${inWin.filter(p => p.unread).length}`);

    // 3. finished comparables: completed listings in the same community, type and beds (asking, not sold)
    const comps = {}, projPaths = inWin.map(p => p.locId);
    const comms = [...new Set(listings.map(r => r.commId).filter(Boolean))];
    for (const c of comms) {
      window.__pfProg = 'comparables ' + comms.indexOf(c) + '/' + comms.length;
      for (let pg = 1; pg <= CFG.compPages; pg++) {
        const p = await get(searchUrl(c, pg, '&cs=completed'));
        const sr = p && p.searchResult; if (!sr) break;
        for (const l of (sr.listings || [])) {
          if (!l.property) continue; const r = row(l.property);
          if (r.cs !== 'completed' || !r.ppsf) continue;
          if (r.path.split('.').some(id => projPaths.includes(+id) || projPaths.includes(id))) continue;   // not the projects themselves
          (comps[`${c}|${r.type}|${r.beds}`] = comps[`${c}|${r.type}|${r.beds}`] || []).push(r.ppsf);
        }
        if (pg >= ((sr.meta || {}).page_count || 1)) break;
      }
    }
    log.push(`communities compared: ${comms.length}`);

    // 4. score, keep, dedupe
    for (const r of listings) {
      const c = comps[`${r.commId}|${r.type}|${r.beds}`] || [];
      r.compN = c.length; r.med = c.length >= CFG.minComps ? median(c) : null;
      r.disc = r.med && r.ppsf ? 1 - r.ppsf / r.med : null;
      const top = TOP_DEV.test(r.project.dev);
      r.score = (r.wording ? 2 : 0) + (r.disc && r.disc > 0 ? 4 * Math.min(1, r.disc / 0.4) : 0) + (top ? 1.5 : 0) + (r.project.delivery <= '2027-06-30' ? 1 : 0);
      r.keep = !!r.wording || (r.disc !== null && r.disc >= CFG.minDiscount);
    }
    const groups = {};
    for (const r of listings.filter(r => r.keep)) {
      const k = `${r.project.locId}|${r.beds}|${r.type}|${Math.round((r.size || 0) / 10)}`;
      (groups[k] = groups[k] || []).push(r);
    }
    const kept = Object.values(groups).map(g => { g.sort((a, b) => a.price - b.price || b.score - a.score); g[0].dupes = g.length - 1; return g[0]; })
      .sort((a, b) => b.score - a.score || (b.disc || 0) - (a.disc || 0));
    const top = kept.slice(0, CFG.top);
    const shortlist = top.map((r, i) => [i + 1, r.project.title, r.u, r.project.dev, ym(r.project.delivery), r.project.delivery <= today ? 'handed over' : 'building',
      r.comm, r.building, r.type, r.beds, r.size, r.price, r.ppsf ? Math.round(r.ppsf) : null, r.med ? Math.round(r.med) : null, r.compN,
      r.disc === null ? null : Math.round(r.disc * 100) / 100, r.wording || null, r.listed ? "'" + r.listed : null, r.agency, r.agent, r.dupes, r.phone ? "'" + r.phone : null, r.email || null,
      Math.round(r.score * 10) / 10]);

    // 5. projects and agencies tabs
    const byProj = {};
    for (const r of listings) (byProj[r.project.locId] = byProj[r.project.locId] || []).push(r);
    const projectsTab = Object.values(byProj).map(L => {
      const pr = L[0].project, sl = top.filter(r => r.project === pr).length;
      const med = median(L.map(r => r.ppsf).filter(Boolean)), fin = median(L.map(r => r.med).filter(Boolean));
      return [pr.title, pr.dev, ym(pr.delivery), pr.delivery <= today ? 'handed over' : 'building', L[0].comm || pr.comm, L.length,
              L.filter(r => r.wording).length, sl, med ? Math.round(med) : null, fin ? Math.round(fin) : null, med && fin ? Math.round((1 - med / fin) * 1000) / 1000 : null, pr.url];
    }).filter(x => x[7] > 0).sort((a, b) => b[7] - a[7] || b[5] - a[5]);
    const byAg = {};
    for (const r of listings) { const a = byAg[r.agency] = byAg[r.agency] || {all: [], sl: []}; a.all.push(r); }
    for (const r of top) byAg[r.agency].sl.push(r);
    const topN = (a, n) => Object.entries(a.reduce((m, x) => (m[x] = (m[x] || 0) + 1, m), {})).sort((x, y) => y[1] - x[1]).slice(0, n).map(x => x[0]).filter(Boolean).join('; ');
    const agencies = Object.entries(byAg).filter(([n, a]) => n && a.sl.length).map(([n, a]) => {
      const r = a.all[0];
      return [n, a.sl.length, a.all.length, topN(a.all.map(x => x.comm), 3), topN(a.sl.map(x => x.agent), 3), r.phone ? "'" + r.phone : null, r.email || null, r.agencySlug ? `${BASE}/en/broker/${r.agencySlug}` : null];
    }).sort((a, b) => b[1] - a[1] || b[2] - a[2]).slice(0, 60);

    const summary = {date: today, window: [from, CFG.dueBy], projects: inWin.length, listings: listings.length, kept: kept.length,
                     shortlist: shortlist.length, projectsTab: projectsTab.length, agencies: agencies.length, minutes: Math.round((Date.now() - t0) / 600) / 100, log};
    window.__pf = {summary, shortlist, projects: projectsTab, agencies};
    return summary;
  };
  window.__pfPart = (name, from = 0, n = 50) => (window.__pf || {})[name] ? window.__pf[name].slice(from, from + n) : 'no result: run __pfRun first';
  window.__jobs = window.__jobs || {};
  window.__start = window.__start || ((name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; });
  window.__wait = window.__wait || (async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: call __wait again'; });
  return 'ready: __pfRun, __pfPart';
})();
