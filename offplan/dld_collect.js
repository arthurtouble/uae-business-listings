// Registered sale prices for the off-plan tracker, from the Dubai Land Department (DLD) sales register as published
// by dubairealestatedata.com (free JSON files, CC BY 4.0, updated weekly, no sign-in). Runs in the Claude desktop
// app's built-in browser pane, on any page of https://www.dubairealestatedata.com. Read-only.
// The register's own search page (dubailand.gov.ae) sits behind a CAPTCHA, so it is not read here.
//   await __dldList()              -> every project as "slug|name|area|median AED per sqft|sales in 12 months" lines
//   __start('dld', () => __dldSales(['slug', …]))  then  await __wait('dld')  -> {through, projects: {slug: {...}}} for
//                                     the projects that sheet_edits.py picked (about a second each)
(() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const get = async u => { const r = await fetch(u); if (!r.ok) throw new Error(r.status + ' ' + u); return r.json(); };
  const v = m => (m && m.value) || null;
  window.__dldList = async () => (await get('/data/projects.json')).projects
    .map(p => [p.slug, p.name, p.area, Math.round(v(p.medianPricePerSqftAed12m) || 0), (p.medianPricePerSqftAed12m || {}).n || 0].join('|')).join('\n');
  window.__dldSales = async slugs => {
    const out = {through: null, projects: {}, failed: []};
    for (const s of slugs) {
      try {
        const j = await get(`/data/projects/${s}.json`), p = j.prices || {};
        out.through = j.provenance.dataThrough;
        out.projects[s] = {
          name: j.name, url: j.url, sales12m: p.sales12m || 0, psf: v(p.medianPricePerSqftAed), n: (p.medianPricePerSqftAed || {}).n || 0,
          sizes: (p.bySize || []).map(b => ({size: b.size, price: v(b.medianPriceAed), psf: v(b.medianPricePerSqftAed), n: (b.medianPriceAed || {}).n || 0, sqm: b.medianSizeSqm})),
          latest: (p.latestSales || []).map(x => ({date: x.date, price: x.priceAed, psf: x.pricePerSqftAed, unit: x.unit, sqm: x.sizeSqm, sale: x.sale})),
        };
      } catch (e) { out.failed.push(s); }
      await sleep(400);
    }
    return out;
  };
  window.__jobs = window.__jobs || {};
  window.__start = window.__start || ((name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; });
  window.__wait = window.__wait || (async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: call __wait again'; });
  return 'ready: __dldList, __dldSales';
})();
