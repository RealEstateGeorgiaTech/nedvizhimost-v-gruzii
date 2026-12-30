{
  // grow bars when their block scrolls into view
  for (const rows of document.querySelectorAll('.rows')) {
    const bars = rows.querySelectorAll('.bar i[data-w]');
    const grow = () => bars.forEach(b => b.style.width = b.dataset.w + '%');
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver(e => { if (e.some(x => x.isIntersecting)) { grow(); io.disconnect(); } });
      io.observe(rows);
    } else grow();
  }
  // label stacked table cells on phones
  for (const t of document.querySelectorAll('table.stack')) {
    const h = [...t.rows[0].cells].map(c => c.textContent.trim());
    for (const r of [...t.rows].slice(1)) [...r.cells].forEach((c, i) => c.dataset.l = h[i] || '');
  }
  const track = (event, extra) => { (window.dataLayer = window.dataLayer || []).push({event, ...extra}); };
  const place = {page_path: location.pathname, language: document.documentElement.lang};
  // lead forms: success is shown only when the server confirms delivery
  for (const f of document.querySelectorAll('form[data-lead]')) {
    f.addEventListener('submit', async e => {
      e.preventDefault();
      if (!f.reportValidity()) return;
      const box = f.querySelector('.ok'), btn = f.querySelector('button[type=submit]');
      btn.disabled = true;
      let sent = false;
      try {
        const r = await fetch(f.getAttribute('action'), {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({...Object.fromEntries(new FormData(f)), page: location.href})});
        sent = r.ok;
      } catch (err) {}
      box.textContent = sent ? box.dataset.sent : box.dataset.failed;
      box.classList.toggle('err', !sent);
      box.style.display = 'block';
      btn.disabled = false;
      if (sent) { track('lead_submit', place); f.reset(); }
    });
  }
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href]');
    if (a && /^(mailto:|tel:|https:\/\/(wa\.me|t\.me)\/)/.test(a.getAttribute('href'))) track('contact_click', {...place, contact_type: a.protocol.replace(':', '')});
  });
  // consent
  const bar = document.querySelector('.consent');
  if (bar) {
    let saved = null; try { saved = localStorage.getItem('consent'); } catch (err) {}
    if (!saved) bar.hidden = false;
    for (const b of bar.querySelectorAll('[data-consent]')) b.addEventListener('click', () => {
      const v = b.dataset.consent; try { localStorage.setItem('consent', v); } catch (err) {}
      if (window.gtag) gtag('consent', 'update', {ad_storage: v, ad_user_data: v, ad_personalization: v, analytics_storage: v});
      if (v === 'granted') track('consent_granted', {});
      bar.hidden = true;
    });
    const again = document.querySelector('[data-cookies]'); if (again) again.addEventListener('click', () => { bar.hidden = false; });
    if (saved === 'granted') track('consent_granted', {});
  }
  // price history chart
  const fig = document.getElementById('pricechart');
  if (fig) {
    const svg = fig.querySelector('svg'), series = JSON.parse(fig.dataset.series), css = getComputedStyle(document.documentElement);
    const line = css.getPropertyValue('--line'), mute = css.getPropertyValue('--mute'), money = v => '$' + String(v).replace(/\B(?=(\d{3})+$)/g, ' ');
    const years = [...new Set(series.flatMap(x => x.data.map(d => d[0])))].sort();
    const draw = () => {
      const W = svg.clientWidth, H = svg.clientHeight, narrow = W < 520, L = narrow ? 46 : 56, R = 20, T = 24, B = 34, lo = 600, hi = 2000;
      const x = y => L + (y - years[0]) / (years.at(-1) - years[0]) * (W - L - R), yv = v => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
      let g = '';
      for (let v = lo; v <= hi; v += narrow ? 700 : 350) g += `<line x1="${L}" x2="${W - R}" y1="${yv(v)}" y2="${yv(v)}" stroke="${line}"/><text x="${L - 8}" y="${yv(v) + 4}" text-anchor="end" font-size="12" fill="${mute}">${money(v)}</text>`;
      years.forEach((y, i) => { if (!narrow || i % 2 === 0) g += `<text x="${x(y)}" y="${H - 10}" text-anchor="middle" font-size="12" fill="${mute}">${y}</text>`; });
      for (const s of series) {
        g += `<polyline points="${s.data.map(([y, v]) => x(y) + ',' + yv(v)).join(' ')}" fill="none" stroke="${s.color}" stroke-width="3" stroke-linejoin="round"/>`;
        for (const [y, v] of s.data) g += `<circle cx="${x(y)}" cy="${yv(v)}" r="4" fill="#fff" stroke="${s.color}" stroke-width="2.5"/>`;
        const [ly, lv] = s.data.at(-1);
        g += `<text x="${x(ly) - 8}" y="${yv(lv) - 12}" text-anchor="end" font-size="13" font-weight="700" fill="${s.color}">${money(lv)}</text>`;
      }
      svg.innerHTML = g;
    };
    new ResizeObserver(draw).observe(svg);
  }
  // rental yield calculator
  const calc = document.querySelector('[data-calc]');
  if (calc) {
    const $ = n => calc.querySelector(`[name=${n}]`), out = n => calc.querySelector(`[data-out=${n}]`);
    const usd = v => '$' + String(Math.round(v)).replace(/\B(?=(\d{3})+$)/g, ' '), pct = v => v.toFixed(1).replace('.', ',') + '%';
    const run = () => {
      const v = n => Math.max(0, parseFloat($(n).value) || 0);
      const price = v('area') * v('m2'), year = v('area') * v('rent') * (12 - Math.min(12, v('idle')));
      const tax = year * 0.05, net = year - tax - v('costs') * 12;
      out('price').textContent = usd(price); out('year').textContent = usd(year); out('tax').textContent = usd(tax);
      out('net').textContent = (net < 0 ? '−' : '') + usd(Math.abs(net));
      out('gross').textContent = price ? pct(year / price * 100) : '—'; out('netpct').textContent = price ? pct(net / price * 100).replace('-', '−') : '—';
      out('permit').textContent = price >= 150000 ? 'да, если это подтвердит оценка' : 'нет, не хватает ' + usd(150000 - price);
    };
    calc.addEventListener('input', run); run();
  }
}
