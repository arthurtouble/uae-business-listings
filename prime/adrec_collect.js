// Abu Dhabi registered home sales of AED 4M or more, from the official ADREC market page.
// Paste into a tab on https://adrec.gov.ae/en/market-data, then:
//   __start('ad', () => __adrec('2025-06-01', '2026-12-24')); await __wait('ad'); __adOut(0)
(() => {
  const DISTRICTS = ['Al Saadiyat Island', 'Nourai Island', 'Al Jubail Island', 'Al Hidayriyyat', 'Yas Island', 'Ramhan Island',
    'Fahid Island', 'Al Reem Island', 'Al Maryah Island', 'Al Rahah', 'Ghadeer Al Tayr', 'Al Bateen'];
  const FLOOR = 4e6, SQFT = 10.7639, sleep = ms => new Promise(r => setTimeout(r, ms)), sqft = m => m ? Math.round(m * SQFT) : null;
  window.__adrec = async (from, to) => {
    window.__ad = [];
    for (const district of DISTRICTS) {
      for (let page = 0; ; page++) {
        const q = new URLSearchParams({fromDate: from, toDate: to, saleApplicationType: 'all', saleSequence: 'all', municipality: 'all', district,
          projectName: 'all', assetClass: 'residential', propertyType: 'all', page, size: 200, sort: 'property_sale_price_aed,desc', propertyLayout: 'all', language: 'en'});
        const r = await fetch('/api/feature/MarketData/RecentSales?' + q);
        if (!r.ok) throw new Error(`${district} page ${page}: ${r.status}`);
        const j = await r.json();
        for (const x of j.content) if (x.property_sale_price_aed >= FLOOR)
          __ad.push([x.sale_application_datetime, x.district, x.community, x.project_name, x.property_type, x.property_layout, x.property_sale_price_aed,
            sqft(x.property_sold_area_sqm), sqft(x.land_plot_ground_area_sqm), x.property_sold_share, x.sale_application_type, x.sale_sequence]);
        window.__prog = `${district} ${__ad.length}`;
        if (j.last || !j.content.length || j.content.at(-1).property_sale_price_aed < FLOOR) break;
        await sleep(300);
      }
    }
    return {sales: __ad.length};
  };
  window.__adOut = (from, n = 1800) => ({value: __ad.slice(from, from + n).map(x => JSON.stringify(x)).join('\n'), pad: 'x'.repeat(60000)});
  window.__jobs = window.__jobs || {};
  window.__start = (name, fn) => { __jobs[name] = {done: false}; fn().then(r => __jobs[name] = {done: true, result: r}, e => __jobs[name] = {done: true, result: {error: String(e)}}); return 'started ' + name; };
  window.__wait = async (name, secs = 40) => { for (let i = 0; i < secs && !(__jobs[name] || {}).done; i++) await sleep(1000); const j = __jobs[name]; return j && j.done ? j.result : 'still running: ' + window.__prog; };
})();
