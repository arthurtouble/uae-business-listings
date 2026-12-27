// Property Finder: every villa for sale at AED 15-100M in the prime places for a family estate (the user, 27 Dec 2026):
// Emirates Hills, Dubai Hills, the beachfront, Palm Jebel Ali, Saadiyat and the other Abu Dhabi beach islands. Finished and off-plan.
// Paste on any www.propertyfinder.ae page. About two minutes, 75 pages.
//   __start('estates', () => __estateRun()); await __wait('estates'); save __primeOut('estates', 0)... as estates_1.json...
//   __start('ed', () => __estateDetails([paths])); save __primeOut('edetails', 0)... as edetails_1.json...
(() => {
  const PLACES = Object.entries({'Emirates Hills': 58, 'Dubai Hills Estate': 105, 'Palm Jebel Ali': 85, 'Palm Jumeirah': 86, 'Jumeirah': 66, 'The World Islands': 95, 'Dubai Islands': 580,
    'Saadiyat Island': 310, 'Al Hudayriat Island': 256, 'Nurai Island': 308, 'Ramhan Island': 12396});
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const page = async u => {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(u);
        if (r.status === 404 || r.status === 410) return null;
        const m = r.status === 200 && (await r.text()).match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
        if (m) { await sleep(250); return JSON.parse(m[1]).props.pageProps; }
      } catch (e) { /* try again */ }
      await sleep(2000 * (t + 1));
    }
  };
  window.__pr = window.__pr || {rows: [], details: [], log: {}};
  // Rows: [id, path, beds, plot sqft, ask, place, status, listed, agency, title, start of the text]
  window.__estateRun = async () => {
    const out = __pr.estates = [], seen = new Set(), log = {unread: []};
    for (const [name, id] of PLACES) for (const [from, to] of [[15e6, 23e6 - 1], [23e6, 1e8]]) for (let pg = 1; pg <= 30; pg++) {   // the site stops at page 30
      const p = await page(`/en/search?c=1&l=${id}&t=35&fu=0&ob=mr&pf=${from}&pt=${to}&page=${pg}`), s = p && p.searchResult;
      if (p === null) break;                             // past the last page
      if (!s) { log.unread.push([name, pg]); if (log.unread.length > 3) return {ads: out.length, log, stopped: 'too many unread pages'}; continue; }
      if (pg === 1) log[name] = (log[name] || 0) + (s.meta || {}).total_count;
      const L = (s.listings || []).filter(l => l.property);
      for (const {property: a} of L) {
        if (seen.has(a.id)) continue;
        seen.add(a.id);
        out.push([a.id, a.share_url.split('propertyfinder.ae')[1], a.bedrooms, (a.size || {}).value, (a.price || {}).value, (a.location_tree || []).map(x => x.name), a.completion_status,
          (a.listed_date || '').slice(0, 10), (a.broker || {}).name || '', a.title, (a.description || '').slice(0, 250), a.is_direct_from_developer ? 1 : 0]);
      }
      window.__prog = `${name} page ${pg}, ${out.length} ads`;
      if (!L.length || pg >= ((s.meta || {}).page_count || 1)) break;
    }
    return {ads: out.length, log};
  };
  // [path, ask, built-up, plot, price drop, year built, sales of like homes, full text, WhatsApp link]
  window.__estateDetails = async paths => {
    const out = __pr.edetails = [];
    for (const u of paths) {
      const p = await page(u), a = ((p || {}).propertyResult || {}).property;
      if (!a) { out.push([u, null]); continue; }
      const w = (a.contact_options || []).find(x => x.type === 'whatsapp');
      out.push([u, (a.price || {}).value, a.built_up_area || null, a.plot_size || null, a.is_price_drop ? 1 : 0, ((a.location || {}).building_details || {}).completion_year || null,
        ((a.similar_price_transactions || {}).buy || []).map(x => [x.date.slice(0, 10), +x.amount, x.size]), a.description || '', w ? w.link : null]);
      window.__prog = `details ${out.length}/${paths.length}`;
    }
    return {read: out.filter(d => d[1]).length, gone: out.filter(d => !d[1]).map(d => d[0])};
  };
  // As many whole lines as fit in one saved result; call again from `next` until next === total.
  window.__primeOut = (name, from = 0) => {
    const lines = [];
    let size = 0;
    for (const x of __pr[name].slice(from)) { const l = JSON.stringify(x); if ((size += l.length + 1) > 200000) break; lines.push(l); }
    return {next: from + lines.length, total: __pr[name].length, value: lines.join('\n'), pad: 'x'.repeat(40000)};
  };
  window.__jobs = window.__jobs || {};
  window.__start = (name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; };
  window.__wait = async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: ' + window.__prog; };
  return 'ready: __estateRun, __estateDetails';
})();
