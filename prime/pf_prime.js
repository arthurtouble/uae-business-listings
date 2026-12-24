// Property Finder: homes for sale at AED 5-75M in prime Dubai and Abu Dhabi areas, then the details of the shortlisted ones.
// Runs in the Claude desktop app's built-in browser pane on any www.propertyfinder.ae page. Public pages only, nothing
// saved on the Mac.
//   __start('prime', () => __primeRun())    about 45 minutes; await __wait('prime') says how far it is
//   __primeHomes(); __primeOut('homes', 0)  save each part, going on from `next` until next === total
//   __start('details', () => __primeDetails(__primePick())); __primeOut('details', 0)   plot, built-up size, past sales of like homes
(() => {
  // [location id, name on the site, lowest price in AED]. Areas away from the water only count for large houses.
  const AREAS = [[86, 'Palm Jumeirah', 5e6], [85, 'Palm Jebel Ali', 5e6], [66, 'Jumeirah', 5e6], [9042, 'Bluewaters', 5e6],
    [9754, 'Dubai Harbour', 5e6], [580, 'Dubai Islands', 5e6], [50, 'Dubai Marina', 5e6], [67, 'Jumeirah Beach Residence', 5e6],
    [48, 'Dubai Creek Harbour', 5e6], [95, 'The World Islands', 5e6], [98, 'Umm Suqeim', 1e7], [30, 'Al Sufouh', 5e6],
    [10472, 'Mina Rashid', 5e6], [75, 'Maritime City', 5e6], [36, 'Business Bay', 1e7], [107, 'Dubai Design District', 5e6],
    [104, 'Mohammed Bin Rashid City', 1e7], [58, 'Emirates Hills', 1e7], [105, 'Dubai Hills Estate', 2e7],
    [12935, 'The Oasis by Emaar', 1e7], [6, 'Abu Dhabi', 5e6]];
  const STEPS = [5e6, 6.5e6, 8e6, 1e7, 1.3e7, 1.7e7, 2.2e7, 3e7, 4e7, 5.5e7, 7.5e7], PAUSE = 250;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const page = async (u, strict) => {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(u);
        if (r.status === 404 || r.status === 410) return null;
        const m = r.status === 200 && (await r.text()).match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
        if (m) { await sleep(PAUSE); return JSON.parse(m[1]).props.pageProps; }
      } catch (e) { /* try again */ }
      await sleep(2000 * (t + 1));
    }
    return strict ? undefined : null;
  };
  const WATER = /beach\s?front|private beach|direct beach|beach access|sea\s?front|water\s?front|full (sea|ocean|marina|canal|lagoon)|(sea|ocean|gulf|atlantis|burj al arab|canal|creek|lagoon|marina|water|mangrove|beach) (and [\w ]{3,20} )?views?/gi;
  const OPEN = /unobstructed|uninterrupted|panoramic|full (sea|ocean|beach|palm|atlantis|burj)|open (sea|view)|unblocked|front\s?row|first (row|line)|tip (villa|of)/gi;
  const PARTIAL = /partial|side (sea|view)|partly|community view|road view|sheikh zayed road view/gi;
  const SELLER = /price (drop|reduc)\w*|reduced|motivated|urgent|must sell|below (market|original|op\b)|negotiable|quick sale|best (price|deal)|cash (buyer|only)|vacant/gi;
  const OFFPLAN = /payment plan|handover|off[- ]?plan|\bq[1-4] ?20\d\d/i;
  const words = (t, re) => [...new Set((t.match(re) || []).map(w => w.toLowerCase()))].slice(0, 5).join(', ');
  const out = window.__pr = window.__pr || {rows: [], details: [], log: {}};
  window.__primeRun = async () => {
    out.rows = []; out.log = {};
    const seen = new Set();
    for (const [id, name, low] of AREAS) {
      const log = out.log[name] = {total: 0, read: 0, unread: 0};
      for (let i = 0; i + 1 < STEPS.length; i++) {
        if (STEPS[i + 1] <= low) continue;
        for (let pg = 1; pg <= 60; pg++) {
          const p = await page(`/en/search?c=1&l=${id}&fu=0&ob=mr&pf=${Math.max(STEPS[i], low)}&pt=${STEPS[i + 1] - 1}&page=${pg}`), s = p && p.searchResult;
          if (!s) { log.unread++; break; }
          if (pg === 1) log.total += (s.meta || {}).total_count || 0;
          const L = (s.listings || []).filter(l => l.property);
          for (const {property: a} of L) {
            if (seen.has(a.id)) continue;
            seen.add(a.id); log.read++;
            const t = a.title + ' ' + (a.description || ''), tree = a.location_tree || [], b = a.broker || {};
            out.rows.push([a.id, a.share_url, a.property_type, a.bedrooms, (a.size || {}).value, (a.price || {}).value, tree.map(x => x.name).slice(0, 7),
              a.completion_status, (a.listed_date || '').slice(0, 10), words(t, WATER), words(t, OPEN), words(t, PARTIAL), words(t, SELLER), OFFPLAN.test(t) ? 1 : 0,
              a.is_direct_from_developer ? 1 : 0, b.name || '', b.phone || '', (a.agent || {}).name || '', a.title, (a.location.coordinates || {}).lat, (a.location.coordinates || {}).lon]);
          }
          if (!L.length || pg >= ((s.meta || {}).page_count || 1)) break;
        }
        window.__prog = `${name} ${STEPS[i] / 1e6}M, ${out.rows.length} ads`;
      }
    }
    return {ads: out.rows.length, log: out.log};
  };
  // The ads whose pages to read: one per building, beds and size, because each page shows the last five sales of that size in the building.
  window.__primePick = () => {
    const seen = new Set();
    return out.homes.filter(h => h[6][0] === 'Dubai' && (/^completed$|^$/.test(h[7]) || (h[7] === 'off_plan' && /^(Palm|Jumeirah$|Dubai Harbour|Bluewaters|Umm)/.test(h[6][1])))).filter(h => {
      const k = [...h[6], h[3], Math.round(Math.log(h[4]) / 0.06)].join('|');
      return !seen.has(k) && seen.add(k);
    }).map(h => h[1]);
  };
  window.__primeDetails = async (paths, workers = 3) => {
    out.details = [];
    const queue = [...paths], unread = [];
    const work = async () => {
      while (queue.length) {
        const u = queue.shift(), p = await page(u, true), a = ((p || {}).propertyResult || {}).property;
        if (p === undefined) { unread.push(u); continue; }      // not read is not the same as gone
        const b = a && ((a.location || {}).building_details || {}), s = a && ((a.similar_price_transactions || {}).buy || []);
        out.details.push(a ? [u, (a.price || {}).value, a.built_up_area || null, a.plot_size || null, a.is_price_drop ? 1 : 0, b.completion_year || null,
          b.developer_name || '', s.map(x => [x.date.slice(0, 10), +x.amount, x.size]), (a.description || '').slice(0, 900)] : [u, null]);
        window.__prog = `details ${out.details.length}/${paths.length}`;
      }
    };
    await Promise.all(Array.from({length: workers}, work));
    return {read: out.details.filter(d => d[1]).length, gone: out.details.filter(d => !d[1]).length, unread};
  };
  // One line per home: agents advertise the same home several times. Same place, beds and size within 1% is one home, at its lowest ask.
  // Only homes with a waterfront or open sea view claim. Adds [number of agencies, highest ask, first listed].
  const SEA = /beach|sea|ocean|gulf|atlantis|burj/i;
  window.__primeHomes = () => {
    const groups = {};
    for (const r of out.rows) if (r[9] && !r[14] && r[4] >= 600 && (r[10] || SEA.test(r[9]))) (groups[r[6].join('|') + r[3]] ||= []).push(r);
    out.homes = [];
    for (const g of Object.values(groups)) {
      g.sort((a, b) => a[4] - b[4] || a[5] - b[5]);
      let cur = [];
      for (const r of [...g, null]) {
        if (cur.length && (!r || r[4] > cur[0][4] * 1.01)) {
          const low = cur.reduce((a, b) => b[5] < a[5] ? b : a).slice(0, 19);
          low[1] = low[1].split('propertyfinder.ae')[1]; low[16] = ''; low[18] = (low[18] || '').slice(0, 80);
          out.homes.push([...low, new Set(cur.map(x => x[15])).size, Math.max(...cur.map(x => x[5])), cur.map(x => x[8]).sort()[0]]);
          cur = [];
        }
        if (r) cur.push(r);
      }
    }
    return out.homes.length;
  };
  // As many whole lines as fit in one saved result; call again from `next` until next === total.
  window.__primeOut = (name, from = 0) => {
    const lines = [];
    let size = 0;
    for (const x of out[name].slice(from)) { const l = JSON.stringify(x); if ((size += l.length + 1) > 200000) break; lines.push(l); }
    return {next: from + lines.length, total: out[name].length, value: lines.join('\n'), pad: 'x'.repeat(40000)};
  };
  window.__jobs = window.__jobs || {};
  window.__start = (name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; };
  window.__wait = async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: ' + window.__prog; };
  return 'ready: __primeRun, __primeHomes, __primePick, __primeDetails, __primeOut';
})();
