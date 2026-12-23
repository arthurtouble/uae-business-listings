// Payment plans, official site inspections and resale ads of Dubai projects near handover, for offplan/handover.py.
// Runs in the Claude desktop app's built-in browser pane. Public pages only, nothing saved on the Mac.
// On any www.propertyfinder.ae page:
//   __start('plans', () => __hoPlans())       -> about 15 minutes; then save __hoOut('list') as plans.json
//   __start('ads', () => __hoAds([id, …]))    -> 2-4 bed resale ads in the location ids from "handover.py pick"; save
//                                                __hoOut('ads', 0, 500), __hoOut('ads', 500, 500)… as ads_1.json, ads_2.json…
// On any datadubai.ae page (Dubai Land Department open data, CC BY 4.0: credit "Data Dubai / Continental Club Property"):
//   __start('dd', () => __ddRecord([slug, …])) -> about 3 minutes for the slugs from "handover.py slugs"; save
//                                                __hoOut('dd', 0, 250), __hoOut('dd', 250, 250)… as dd_1.json, dd_2.json…
//   await __ddDeal('<slug>')                  -> one project with its latest sales, for deal.py
(() => {
  const DUE_BY = '2027-12-31', MONTHS_BACK = 18, MIN_SHARE = 40, PAUSE = 300;   // wide: portals' dates are often wrong
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const page = async u => {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(u);
        if (r.status === 404) return null;
        const m = r.status === 200 && (await r.text()).match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
        if (m) { await sleep(PAUSE); return JSON.parse(m[1]).props.pageProps; }
      } catch (e) { /* try again */ }
      await sleep(2000 * (t + 1));
    }
    return null;
  };
  const PRESSURE = /below\s*(the\s*)?(op\b|o\.p|original|purchase|launch|market)|under op\b|urgent|motivated|distress|must sell|need(s)? to sell|quick sale|priced to sell/i;
  const out = window.__ho = window.__ho || {list: [], ads: [], dd: []};
  window.__hoPlans = async () => {
    const d = new Date(); d.setMonth(d.getMonth() - MONTHS_BACK);
    const from = d.toISOString().slice(0, 10), all = [];
    for (let pg = 1; pg <= 130; pg++) {
      const p = await page(`/en/new-projects/lp/dubai?page=${pg}`), s = p && p.searchResult, L = s && s.data && s.data.projects;
      if (!L || !L.length) { if (pg === 1) return {error: 'new-projects page not readable'}; break; }
      for (const x of L) all.push([x.title, (x.developer || {}).name, (x.deliveryDate || '').slice(0, 10), x.constructionPhase, x.constructionProgress,
        null, (x.location || {}).fullName, (x.location || {}).id, x.shareUrl]);
      window.__hoProg = 'list ' + pg;
      if (pg >= (((s.meta || {}).pagination || {}).total || 1)) break;
    }
    const near = all.filter(p => p[2] >= from && p[2] <= DUE_BY); out.list = [];
    let n = 0, unread = 0;
    for (const x of near) {
      const p = await page(x[8]), q = p && p.detailResult;
      if (!q) unread++;
      const plans = ((q || {}).paymentPlans || []).map(k => (k.phases || []).map(h => [h.label, h.value]));
      if (plans.some(k => k.reduce((a, [l, v]) => a + (/hand/.test(l) ? v || 0 : 0), 0) >= MIN_SHARE)) out.list.push([...x, plans]);
      window.__hoProg = 'details ' + ++n + '/' + near.length;
    }
    return {near: near.length, unread, large_final_payment: out.list.length};
  };
  window.__hoAds = async ids => {
    out.ads = [];
    for (const id of ids) {
      for (let pg = 1; pg <= 6; pg++) {
        const p = await page(`/en/search?c=1&l=${id}&fu=0&ob=mr&bdr[]=2&bdr[]=3&bdr[]=4&page=${pg}`), s = p && p.searchResult;
        if (!s) { if (pg === 1) out.ads.push([id, null]); break; }
        for (const {property: a} of (s.listings || []).filter(l => l.property)) {
          const b = a.broker || {};
          out.ads.push([id, a.id, a.share_url, a.property_type, +a.bedrooms || null, (a.size || {}).value, (a.price || {}).value,
            ((a.title + ' ' + (a.description || '')).match(PRESSURE) || [''])[0].toLowerCase(), (a.listed_date || '').slice(0, 10),
            b.name || '', b.phone || '', b.email || '', (a.agent || {}).name || '', a.completion_status]);
        }
        if (pg >= ((s.meta || {}).page_count || 1)) break;
      }
      window.__hoProg = 'ads in ' + (ids.indexOf(id) + 1) + '/' + ids.length + ' projects';
    }
    return {projects: ids.length, ads: out.ads.length, unread: out.ads.filter(a => a[1] === null).length};
  };
  window.__ddRecord = async slugs => {
    out.dd = []; const failed = [];
    for (const s of slugs) {
      let j = null;
      for (let t = 0; t < 3 && !j; t++) {
        try { const r = await fetch(`/projects/${s}.json`); if (r.status === 404) break; if (r.ok) j = await r.json(); } catch (e) { /* try again */ }
        if (!j) await sleep(1500);
      }
      if (!j || !j.registry) { failed.push(s); continue; }
      const g = j.registry, h = j.homes_and_registered_sales || {}, round = x => x && Math.round(x);
      out.dd.push([s, j.entity, g.status, g.completion_date, g.total_units, h.homes_in_unit_register || null, h.offplan_sale_registrations || null,
        h.without_registered_sale_at_least || null, ((j.construction || {}).inspections || []).slice(-8).map(i => [i.date, i.completion_pct]),
        (j.yearly || []).map(y => [y.year, y.n, y.price_median, round(y.psf_median)]),
        (j.bedrooms || []).filter(b => b.price_median).map(b => [b.label, b.price_median, round(b.psf_median), b.n]), round((j.summary || {}).psf_median), j.through]);
      window.__hoProg = 'records ' + out.dd.length + '/' + slugs.length;
      await sleep(150);
    }
    return {ok: out.dd.length, failed};
  };
  window.__ddDeal = async slug => ({value: await (await fetch(`/projects/${slug}.json`)).json(), pad: 'x'.repeat(100000)});
  // One JSON row per line, padded so that the harness saves it to a file. Over about 250 KB it is cut: ask for parts.
  window.__hoOut = (name, from = 0, n = 5000) => ({value: out[name].slice(from, from + n).map(x => JSON.stringify(x)).join('\n'), pad: 'x'.repeat(100000)});
  window.__jobs = window.__jobs || {};
  window.__start = window.__start || ((name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; });
  window.__wait = window.__wait || (async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: call __wait again'; });
  return 'ready: __hoPlans, __hoAds, __ddRecord, __ddDeal, __hoOut';
})();
