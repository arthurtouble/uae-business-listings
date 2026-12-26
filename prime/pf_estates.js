// Property Finder: large villas for a family estate, on 10,000 sq ft of land or more, at AED 15-100M, in Dubai and Abu Dhabi.
// Paste after pf_prime.js on a www.propertyfinder.ae page (it uses that script's __start, __wait and __primeOut).
//   __start('estates', () => __estateRun()); await __wait('estates'); save __primeOut('estates', 0)... as estates_1.json...
//   __start('ed', () => __estateDetails([paths])); save __primeOut('edetails', 0)... as edetails_1.json...
(() => {
  const STEPS = [1.5e7, 1.8e7, 2.1e7, 2.5e7, 3e7, 3.5e7, 4e7, 4.7e7, 5.5e7, 6.5e7, 8e7, 1e8], sleep = ms => new Promise(r => setTimeout(r, ms));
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
    for (const [city, id] of [['Dubai', 1], ['Abu Dhabi', 6]]) for (let i = 0; i + 1 < STEPS.length; i++) for (let pg = 1; pg <= 60; pg++) {
      const p = await page(`/en/search?c=1&l=${id}&t=35&af=10000&fu=0&ob=mr&pf=${STEPS[i]}&pt=${STEPS[i + 1] - 1}&page=${pg}`), s = p && p.searchResult;
      if (!s) { log.unread.push([city, STEPS[i], pg]); break; }
      if (pg === 1) log[city + ' ' + STEPS[i] / 1e6] = (s.meta || {}).total_count;
      const L = (s.listings || []).filter(l => l.property);
      for (const {property: a} of L) {
        if (seen.has(a.id)) continue;
        seen.add(a.id);
        out.push([a.id, a.share_url.split('propertyfinder.ae')[1], a.bedrooms, (a.size || {}).value, (a.price || {}).value, (a.location_tree || []).map(x => x.name), a.completion_status,
          (a.listed_date || '').slice(0, 10), (a.broker || {}).name || '', a.title, (a.description || '').slice(0, 700), a.is_direct_from_developer ? 1 : 0]);
      }
      window.__prog = `${city} ${STEPS[i] / 1e6}M page ${pg}, ${out.length} ads`;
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
  return 'ready: __estateRun, __estateDetails';
})();
