// Static site + lead form for Railway. No dependencies.
// Env: CF_ACCOUNT_ID + CF_EMAIL_TOKEN + LEAD_TO (email), or LEAD_WEBHOOK_URL, or TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID. Without one of them the form reports an error.
const http = require('http'), fs = require('fs'), path = require('path');
const ROOT = path.join(__dirname, 'site'), PORT = process.env.PORT || 3000;
const {host: HOST, redirects: REDIRECTS} = JSON.parse(fs.readFileSync(path.join(__dirname, 'redirects.json'), 'utf8'));
const TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml', '.xml': 'application/xml; charset=utf-8', '.txt': 'text/plain; charset=utf-8'};
const SECURITY = {'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin', 'X-Frame-Options': 'SAMEORIGIN'};
const hits = new Map();
setInterval(() => hits.clear(), 10 * 60 * 1000).unref();

const send = (res, code, body, headers = {}) => { res.writeHead(code, {...SECURITY, ...headers}); res.end(body); };
const move = (res, to) => send(res, 301, '', {Location: to, 'Cache-Control': 'public, max-age=3600'});

async function deliver(lead) {
  const text = Object.entries(lead).map(([k, v]) => `${k}: ${v}`).join('\n');
  const E = process.env, post = (url, body, headers) => fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json', ...headers}, body: JSON.stringify(body), signal: AbortSignal.timeout(8000)});
  let r;
  if (E.CF_ACCOUNT_ID && E.CF_EMAIL_TOKEN && E.LEAD_TO) {
    // Free on Cloudflare while LEAD_TO is a verified destination address in the account
    r = await post(`${E.CF_API || 'https://api.cloudflare.com'}/client/v4/accounts/${E.CF_ACCOUNT_ID}/email/sending/send`,
      {from: `forms@${HOST}`, to: E.LEAD_TO, subject: `New request from ${HOST}`, text}, {Authorization: `Bearer ${E.CF_EMAIL_TOKEN}`});
    const j = await r.json().catch(() => ({}));
    const res = j.result || {};
    if (!r.ok || !j.success || (res.permanent_bounces || []).length || (res.suppressed_recipients || []).length) throw new Error(`Cloudflare email ${r.status} ${JSON.stringify(j.errors || [])}`);
    return;
  }
  if (E.LEAD_WEBHOOK_URL) r = await post(E.LEAD_WEBHOOK_URL, lead);
  else if (E.TELEGRAM_BOT_TOKEN && E.TELEGRAM_CHAT_ID) r = await post(`https://api.telegram.org/bot${E.TELEGRAM_BOT_TOKEN}/sendMessage`, {chat_id: E.TELEGRAM_CHAT_ID, text});
  else throw new Error('no lead destination configured');
  if (!r.ok) throw new Error('lead destination answered ' + r.status);
}

function lead(req, res) {
  const json = (code, ok) => send(res, code, JSON.stringify({ok}), {'Content-Type': 'application/json', 'Cache-Control': 'no-store'});
  if (req.method !== 'POST') return json(405, false);
  const ip = req.headers['cf-connecting-ip'] || (req.headers['x-forwarded-for'] || '').split(',')[0] || req.socket.remoteAddress;
  hits.set(ip, (hits.get(ip) || 0) + 1);
  if (hits.get(ip) > 8) return json(429, false);
  let raw = '', big = false;
  req.on('data', c => { if (big) return; raw += c; if (raw.length > 20000) { big = true; raw = ''; json(413, false); } });
  req.on('end', async () => {
    if (big) return;
    let d; try { d = JSON.parse(raw); } catch { return json(400, false); }
    if (!d || typeof d !== 'object') return json(400, false);
    if (d.website) return json(200, true); // honeypot
    const clean = {site: HOST};
    for (const [k, v] of Object.entries(d).slice(0, 14)) if (/^[a-z_]{1,20}$/.test(k) && k !== 'website' && v) clean[k] = String(v).slice(0, 2000);
    clean.site = HOST;
    if (!clean.name || !clean.contact) return json(400, false);
    try { await deliver(clean); json(200, true); } catch (e) { console.error('lead not delivered:', e.message); json(502, false); }
  });
}

http.createServer((req, res) => {
  let url; try { url = new URL(req.url, "http://x"); decodeURIComponent(url.pathname); } catch { return send(res, 400, 'Bad request'); }
  const p = decodeURIComponent(url.pathname), host = (req.headers.host || '').toLowerCase().replace(/:\d+$/, '');
  if (p === '/healthz') return send(res, 200, 'ok');
  if (p === '/api/lead') return lead(req, res);
  if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, '');
  const bare = host.replace(/^www\./, ''), old = REDIRECTS[bare];
  if (old) {
    const key = p.replace(/index\.html$/, '').replace(/\/?$/, '/');
    return move(res, `https://${HOST}${old[key] || old['*']}${url.search}`);
  }
  if (bare === HOST && host !== HOST) return move(res, `https://${HOST}${req.url}`);
  if (/\/index\.html$/.test(p)) return move(res, p.replace(/index\.html$/, '').replace(/^\/{2,}/, '/') + url.search);
  const file = path.join(ROOT, path.normalize(p));
  if (file !== ROOT && !file.startsWith(ROOT + path.sep)) return send(res, 404, '');
  let target = file, st = null;
  try { st = fs.statSync(file); } catch {}
  if (st && st.isDirectory()) {
    if (!p.endsWith('/')) return move(res, p.replace(/^\/{2,}/, '/') + '/' + url.search);
    target = path.join(file, 'index.html'); st = fs.existsSync(target) && fs.statSync(target);
  }
  if (!st || !st.isFile()) return send(res, 404, fs.readFileSync(path.join(ROOT, '404.html')), {'Content-Type': TYPES['.html']});
  const ext = path.extname(target);
  send(res, 200, req.method === 'HEAD' ? '' : fs.readFileSync(target), {'Content-Type': TYPES[ext] || 'application/octet-stream', 'Cache-Control': ext === '.html' ? 'public, max-age=300' : 'public, max-age=86400'});
}).listen(PORT, () => console.log(`${HOST} on ${PORT}`));
