// Runs in the Claude desktop app's browser pane, on a page of the site being read. No downloads.
// The browser remembers what it saw last time (localStorage of that site), so each run returns only
// what changed: new listings (with their page text), removed listings and price changes. The result
// is small enough to come back as the tool's answer, which the run saves to browser/inbox/<site>.json.
//
//   await __collect('bfs_com')              -> {site, pages, total, new:[rows], removed:[urls], price:[[url, price]]}
//   await __details('bfs_com', [urls])      -> [{u, ...}]   (dubizzle: run on each city site for its own URLs)
//   __commit('bfs_com')                     -> saves what __collect saw as the new "last time" (only after the cloud saved it)
//   await __collect(site, {seed:true})     -> first run: remember everything, return counts only
//   __start('c', () => __collect('aceelites')) then await __wait('c')  -> same, for reads that take longer than one call
(() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const PERSONAL = /(@[a-z0-9.-]+\.[a-z]{2,})|(\+\d[\d\s-]{8,}\d)|(\b0\d{8,9}\b)/gi;
  const parse = html => new DOMParser().parseFromString(html, 'text/html');
  const txt = e => (e ? e.textContent.replace(/\s+/g, ' ').trim() : '');
  const rawText = (doc, root, cap = 4000) => {           // same as raw_text() in fetch.py
    doc.querySelectorAll('script,style,noscript,svg,header,footer,nav,iframe,form').forEach(e => e.remove());
    const node = root || doc.querySelector('main') || doc.body;
    if (!node) return '';
    const out = [], w = doc.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) { const s = w.currentNode.nodeValue.replace(/[ \t ]+/g, ' ').trim(); if (s) out.push(s); }
    return out.join('\n').replace(PERSONAL, '[removed]').slice(0, cap);
  };
  const get = async u => {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(u, {credentials: 'include'});
        if (r.status === 429 || r.status === 503) { await sleep(5000 * (t + 1)); continue; }
        return r.status === 200 ? await r.text() : null;
      } catch (e) { await sleep(2000 * (t + 1)); }
    }
    return null;
  };
  const nextData = html => { const m = html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/); try { return m ? JSON.parse(m[1]) : null; } catch (e) { return null; } };
  const find = (o, pred, d = 0) => {
    if (d > 12 || !o || typeof o !== 'object') return null;
    if (pred(o)) return o;
    for (const v of Array.isArray(o) ? o : Object.values(o)) { const f = find(v, pred, d + 1); if (f) return f; }
    return null;
  };

  // ---- each site: how to read its search pages into rows {u, price, ...} (same fields fetch.py saves)
  const SITES = {
    bfs_com: {
      page: p => 'https://uae.businessesforsale.com/emirates/search' + (p === 1 ? '' : '/businesses-for-sale-' + p), max: 60,
      rows: html => [...parse(html).querySelectorAll('.result-table')].map(c => {
        const a = c.querySelector('.result-header h2 a'); if (!a) return null;
        const f = {}; c.querySelectorAll('.financial-fact').forEach(x => { const dt = x.querySelector('dt'), dd = x.querySelector('dd'); if (dt && dd) f[txt(dt).replace(/:$/, '')] = txt(dd); });
        const d = c.querySelector('.result-middle-description p');
        return {t: txt(a), u: a.href.startsWith('http') ? a.href : new URL(a.getAttribute('href'), location.origin).href,
                loc: txt(c.querySelector('.t-loc .result-cell')), f, d: txt(d).replace('More details »', '').trim(), price: f['Asking Price'] || ''};
      }).filter(Boolean),
      detail: (u, html) => ({u, text: rawText(parse(html))}),
    },
    dubizzle: {
      page: p => 'https://uae.dubizzle.com/classified/business-industrial/businesses-for-sale/?page=' + p, max: 40, pause: 800,
      rows: html => {
        const hits = find(nextData(html), o => Array.isArray(o) && o.length && o[0] && typeof o[0] === 'object' && 'absolute_url' in o[0] && 'details' in o[0]) || [];
        return hits.map(x => ({t: (x.name && x.name.en) || x.name, price: x.price, u: (x.absolute_url || {}).en,
          loc: (((x.location_list || {}).en) || []).slice(1).reverse().join(', '), cat: (((x.category || {}).en) || [])[2] || null,
          date: x.added ? new Date(x.added * 1000).toISOString().slice(0, 10) : ''})).filter(r => r.u);
      },
      detail: (u, html) => {
        const f = find(nextData(html), o => o.description && (o.uuid || o.object_id) && 'details' in o);
        if (!f) return null;
        return {u, desc: String(f.description || '').replace(PERSONAL, '[removed]').slice(0, 4000), posted: f.posted_timestamp || '',
                loc: f.location && typeof f.location === 'object' ? JSON.stringify(f.location).slice(0, 300) : f.location};
      },
    },
    aceelites: {
      page: p => 'https://aceelites.com/city/dubai/' + (p === 1 ? '' : 'page/' + p + '/'), max: 30,
      rows: html => [...parse(html).querySelectorAll('.item-wrap')].map(c => {
        const a = c.querySelector('.item-title a') || c.querySelector('h2 a'); if (!a) return null;
        const all = c.textContent.replace(/\s+/g, ' ');
        return {t: txt(a), u: a.href, price: (all.match(/AED\s?[\d,]+/) || [''])[0], cat: txt(c.querySelector('[class*=type]')),
                loc: txt(c.querySelector('address, .item-address')), size: (all.match(/([\d,]+)\s*sqft/i) || ['', ''])[1]};
      }).filter(Boolean),
      detail: (u, html) => {
        const d = parse(html);
        d.querySelectorAll('.property-contact-agent-wrap, #property-contact-agent-wrap, .agent-detail, .similar-property-wrap, .sidebar, aside').forEach(e => e.remove());
        return {u, title: txt(d.querySelector('h1')), text: rawText(d, d.querySelector('.property-view, .property-detail-wrap, main, #main-wrap'))};
      },
    },
    bxb: {   // open https://app.bxb.ae/search/ first; its sitemap lists every listing page
      urls: async () => { const x = await get('https://app.bxb.ae/sitemap.xml'); return x ? [...new Set([...x.matchAll(/<loc>(https:\/\/app\.bxb\.ae\/sale\/listing\/[^<]+)<\/loc>/g)].map(m => m[1]))] : null; },
      detail: (u, html) => {
        const d = parse(html), title = txt(d.querySelector('h1')), lines = rawText(d, null, 20000).split('\n');
        const LABELS = ['asking price', 'for', '% of shares for sale', 'business sale type', 'emirate', 'area', 'sector & subsector', 'year established',
                        'number of employees', 'reason for sale', 'business attributes', 'products and services', 'business overview', 'company gallery', 'disclaimer'];
        const o = {u}; let cur = null;
        for (const s of lines) {
          const l = s.toLowerCase();
          if (LABELS.includes(l) || /^annual (revenue|profit|net profit|ebitda)/.test(l)) { cur = l; o[cur] = []; continue; }
          if (l.startsWith('copyright')) cur = null;
          if (cur && cur !== 'disclaimer' && cur !== 'company gallery') o[cur].push(s);
        }
        for (const k of Object.keys(o)) if (Array.isArray(o[k])) o[k] = o[k].join(' ').slice(0, 700);
        const m = lines.join('\n').match(/Listing ID:\s*(\S+)/); o.ref = m ? m[1] : ''; o.title = title;
        return o;
      },
    },
  };

  const KEY = s => '__listings_' + s;
  window.__collect = async (site, opt = {}) => {
    const S = SITES[site]; if (!S) return {error: 'unknown site'};
    const now = {}; let pages = 0;
    if (S.urls) {
      const us = await S.urls(); if (!us) return {site, error: 'sitemap not readable'};
      us.forEach(u => now[u] = {u}); pages = 1;
    } else {
      const seen = new Set();
      for (let p = 1; p <= S.max; p++) {
        const html = await get(S.page(p)); if (!html) { if (p === 1) return {site, error: 'search page not readable (check, block or sign-in?)'}; break; }
        const rows = S.rows(html).filter(r => !seen.has(r.u)); if (!rows.length) break;
        rows.forEach(r => { seen.add(r.u); now[r.u] = r; }); pages = p;
        await sleep(S.pause || 400);
      }
    }
    let last = null; try { last = JSON.parse(localStorage.getItem(KEY(site)) || 'null'); } catch (e) {}
    window['__pending_' + site] = Object.fromEntries(Object.entries(now).map(([u, r]) => [u, r.price ?? '']));
    if (opt.seed) { __commit(site); return {site, pages, total: Object.keys(now).length, seeded: true}; }
    if (!last) return {site, pages, total: Object.keys(now).length, error: 'no memory from last time: run with {seed:true} after a full refresh'};
    const fresh = Object.values(now).filter(r => !(r.u in last));
    const removed = Object.keys(last).filter(u => !(u in now));
    const price = Object.values(now).filter(r => r.u in last && String(r.price ?? '') !== String(last[r.u])).map(r => [r.u, r.price]);
    return {site, pages, total: Object.keys(now).length, new: fresh, removed, price};
  };
  window.__commit = site => { const p = window['__pending_' + site]; if (!p) return 'nothing to commit'; localStorage.setItem(KEY(site), JSON.stringify(p)); return 'saved ' + Object.keys(p).length; };
  window.__details = async (site, urls) => {
    const S = SITES[site], out = [];
    for (const u of urls) { const html = await get(u); if (html) { try { const e = S.detail(u, html); if (e) out.push(e); } catch (x) {} } await sleep(S.pause || 500); }
    return out;
  };
  // Long reads can outlast one tool call: start them, then ask for the answer in later calls.
  window.__jobs = window.__jobs || {};
  window.__start = (name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; };
  window.__wait = async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: call __wait again'; };
  return 'ready: ' + Object.keys(SITES).join(', ');
})();
