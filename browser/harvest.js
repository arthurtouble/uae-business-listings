// Runs inside the Claude desktop app's browser pane, on a page of the site being read.
// It fetches pages of that same site the way the open page would, keeps only the part the
// Python parsers need, and saves the result to ~/Downloads as one JSON file {url: html}.
// Usage (paste this file, then):  await __harvest(CONFIG)  -> summary
// CONFIG for a list:    {file, list: {first, next: "…{p}…", from: 2, max: 60, keep: "css selector" | "nextdata" | "raw", stop: "css selector" | "nextdata-urls"}}
// CONFIG for details:   {file, urls: [...], keep: "body"}
window.__harvest = async function (cfg) {
  const out = {}, sleep = ms => new Promise(r => setTimeout(r, ms));
  const take = (html, keep) => {
    if (keep === 'raw') return html;
    if (keep === 'nextdata') { const m = html.match(/<script id="__NEXT_DATA__"[^>]*>[\s\S]*?<\/script>/); return m ? m[0] : ''; }
    const d = new DOMParser().parseFromString(html, 'text/html');
    if (keep === 'body') {
      d.querySelectorAll('script:not(#__NEXT_DATA__), style, noscript, svg, iframe').forEach(e => e.remove());
      const nd = html.match(/<script id="__NEXT_DATA__"[^>]*>[\s\S]*?<\/script>/);
      return '<title>' + (d.title || '') + '</title>' + (d.body ? d.body.innerHTML : '') + (nd ? nd[0] : '');
    }
    return [...d.querySelectorAll(keep)].map(e => e.outerHTML).join('\n');
  };
  const get = async u => {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(u, {credentials: 'include'});
        if (r.status === 429 || r.status === 503) { await sleep(5000 * (t + 1)); continue; }
        return {status: r.status, text: r.status === 200 ? await r.text() : ''};
      } catch (e) { await sleep(2000 * (t + 1)); }
    }
    return {status: 0, text: ''};
  };
  let errors = 0;
  if (cfg.list) {
    const L = cfg.list, seen = new Set();
    for (let p = 1; p <= (L.max || 60); p++) {
      const u = p === 1 ? L.first : L.next.replace('{p}', p);
      const r = await get(u);
      if (r.status !== 200) { if (p > 1) break; errors++; break; }
      const kept = take(r.text, L.keep);
      let fresh = 0;
      if (L.stop === 'nextdata-urls') {
        for (const m of kept.matchAll(/"absolute_url":\{"en":"([^"]+)"/g)) if (!seen.has(m[1])) { seen.add(m[1]); fresh++; }
      } else if (L.stop) {
        const d = new DOMParser().parseFromString(kept, 'text/html');
        for (const e of d.querySelectorAll(L.stop)) { const k = e.textContent.trim().slice(0, 200); if (!seen.has(k)) { seen.add(k); fresh++; } }
      } else fresh = 1;
      if (!fresh) break;
      out[u] = kept;
      await sleep(L.pause || 400);
    }
  }
  for (const u of cfg.urls || []) {
    const r = await get(u);
    if (r.status === 200) out[u] = take(r.text, cfg.keep || 'body'); else errors++;
    await sleep(cfg.pause || 400);
  }
  window.__H = out;
  const blob = new Blob([JSON.stringify(out)], {type: 'application/json'});
  const a = Object.assign(document.createElement('a'), {href: URL.createObjectURL(blob), download: cfg.file});
  document.body.appendChild(a); a.click(); a.remove();
  return {file: cfg.file, pages: Object.keys(out).length, errors, bytes: blob.size};
};
'ready';
