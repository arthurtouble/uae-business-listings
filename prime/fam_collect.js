// Registered Dubai sales since 1 January with who sold each home (owner or developer), from famproperties.com's public pages.
// Paste into a tab on https://famproperties.com/transactions/sale, then:
//   __start('fam', () => __fam()); await __wait('fam'); save __famOut(0), __famOut(1500)... as fam_1.json, fam_2.json...
// Rows: [place, off-plan or ready, type and floor, price, sqft (plot for villas), beds, date, seller]
(() => {
  const AREAS = ['palm-jebel-ali', 'palm-jumeirah', 'dubai-harbour', 'jumeirah-first', 'bluewaters-island'];
  const sleep = ms => new Promise(r => setTimeout(r, ms)), MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const num = s => +String(s || '').replace(/[^\d.]/g, '');
  const parse = tr => {
    const [a, b, c, d] = [...tr.children].map(x => x.textContent.replace(/\s+/g, ' ').trim());
    const w = a.match(/^(.*?)(Off-plan|Ready)(.*)$/) || [null, a, '', ''], m = d.match(/(\d+) (\w{3})\w* (\d{4})\s*(\w*)/) || [];
    return [w[1], w[2], w[3], num((b.match(/AED ([\d,]+?)AED/) || [])[1]), num((c.match(/^([\d,]+) sqft/) || [])[1]), num((c.match(/sqmt\s*(\d+) bed/) || [])[1]),
      m[3] ? `${m[3]}-${String(MONTHS.indexOf(m[2]) + 1).padStart(2, '0')}-${m[1].padStart(2, '0')}` : '', m[4] || ''];
  };
  window.__fam = async (areas = AREAS) => {
    window.__fs = []; const log = {};
    for (const area of areas) {
      let last = '', n = 0;
      for (let pg = 1; pg <= 250; pg++) {
        let html = null, status = 0;
        for (let t = 0; t < 3 && html === null; t++) {
          const r = await fetch(`/transactions/sale/${area}${pg > 1 ? '?page=' + pg : ''}`); status = r.status;
          if (r.ok) html = await r.text(); else if (status === 404) break; else await sleep(3000);
        }
        if (html === null) { log[area + ' ' + pg] = status; break; }
        const rows = [...new DOMParser().parseFromString(html, 'text/html').querySelectorAll('table tbody tr')].map(parse), key = JSON.stringify(rows);
        if (!rows.length || key === last) break;
        last = key; n += rows.length; __fs.push(...rows);
        window.__prog = `${area} page ${pg}, ${__fs.length} sales`;
        if (rows.length < 25) break;
        await sleep(300);
      }
      log[area] = n;
    }
    return {sales: __fs.length, log};
  };
  window.__famOut = (from, n = 1500) => ({value: __fs.slice(from, from + n).map(x => JSON.stringify(x)).join('\n'), pad: 'x'.repeat(60000)});
  window.__jobs = window.__jobs || {};
  window.__start = (name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; };
  window.__wait = async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: ' + window.__prog; };
})();
