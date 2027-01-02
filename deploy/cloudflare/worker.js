// Serves the dashboard and the small write endpoints: the three nginx also provides on the PC, typed spending and monthly limits.
// Every request must carry a valid Cloudflare Access token. Anything unclear is refused.

const HEADERS = {
  'Cache-Control': 'no-store, private',
  'X-Robots-Tag': 'noindex, nofollow, noarchive',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'no-referrer',
  'Strict-Transport-Security': 'max-age=31536000',
  // Keep identical to deploy/nginx.conf (checked by tests/test_cloud.py).
  'Content-Security-Policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://tile.openstreetmap.org; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
};
const UPLOAD = /^\/api\/upload\/([A-Za-z0-9._-]{1,150}\.(?:pdf|jpe?g|png|csv|xlsx|heic|webp))$/i;
const SUGGEST = /^\/api\/suggest\/(sg-[0-9]{8}-[0-9]{6}-[A-Za-z0-9]{4,10}\.json)$/;
// Typed spending: every save, edit or delete is its own record (id.rev), so two phones never overwrite each other.
const ENTRY = /^\/api\/entries\/(en-[0-9]{14}-[a-z0-9]{6}\.[0-9]{13})\.json$/;
// Code, fonts and the map library hold no personal data, so the browser may keep them. Names in /assets/ change with the content.
const KEEP = /^\/(?:(assets)|fonts|vendor)\//;
// Published only when the owner turned it on, and never the ones showing an IC number (scripts/receipts_online.py).
const RECEIPT = /^\/receipts\/[0-9]{4}\/[A-Za-z0-9][A-Za-z0-9._-]*\.(?:pdf|jpe?g|png|webp)$/i;
const KEYS_TTL = 3600 * 1000;
let keyCache = { url: '', at: 0, keys: [] };

function reply(body, status = 200, type = 'text/plain; charset=utf-8') {
  return new Response(body, { status, headers: { ...HEADERS, 'Content-Type': type } });
}

function bytes(part) {
  const s = atob(part.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(s, (c) => c.charCodeAt(0));
}
const json = (part) => JSON.parse(new TextDecoder().decode(bytes(part)));

async function signingKey(team, kid) {
  const url = team + '/cdn-cgi/access/certs';
  const find = () => keyCache.url === url && keyCache.keys.find((k) => k.kid === kid);
  const age = Date.now() - keyCache.at;
  // An unknown key id means Access rotated its keys: refetch, at most once a minute.
  if (keyCache.url !== url || age > KEYS_TTL || (!find() && age > 60000)) {
    const r = await fetch(url);
    if (!r.ok) throw new Error('certs');
    keyCache = { url, at: Date.now(), keys: (await r.json()).keys };
  }
  return find();
}

async function signedIn(request, env) {
  const team = env.TEAM_DOMAIN, aud = env.POLICY_AUD;
  const token = request.headers.get('Cf-Access-Jwt-Assertion');
  if (!team || !aud || !token) return false;
  try {
    const [h, p, s, extra] = token.split('.');
    if (!s || extra !== undefined) return false;
    const head = json(h), claims = json(p), now = Date.now() / 1000;
    if (head.alg !== 'RS256' || claims.iss !== team) return false;
    if (![].concat(claims.aud).includes(aud)) return false;
    if (!(claims.exp > now) || (claims.nbf && claims.nbf > now + 60)) return false;
    const jwk = await signingKey(team, head.kid);
    if (!jwk) return false;
    const alg = { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' };
    const key = await crypto.subtle.importKey('jwk', { kty: jwk.kty, n: jwk.n, e: jwk.e }, alg, false, ['verify']);
    return await crypto.subtle.verify(alg, key, bytes(s), new TextEncoder().encode(h + '.' + p));
  } catch {
    return false;
  }
}

// Returns the body, or a Response explaining why it was refused.
async function readBody(request, max) {
  if (request.headers.get('X-FT') !== '1') return reply('Forbidden', 403);
  if (Number(request.headers.get('Content-Length')) > max) return reply('Too large', 413);
  const body = await request.arrayBuffer();
  if (body.byteLength > max) return reply('Too large', 413);
  if (!body.byteLength) return reply('Empty', 400);
  return body;
}

async function putOnce(request, env, key, max) {
  if (request.method !== 'PUT') return reply('Method not allowed', 405);
  const body = await readBody(request, max);
  if (body instanceof Response) return body;
  // Never overwrite a file that is already waiting to be collected.
  if ((await env.INBOX.list({ prefix: key, limit: 1 })).keys.some((k) => k.name === key)) return reply('Exists', 409);
  await env.INBOX.put(key, body);
  return reply('', 201);
}

async function receiptTicks(request, env) {
  if (request.method === 'GET') return reply((await env.INBOX.get('receipts.json')) || '{}', 200, 'application/json');
  if (request.method !== 'PUT') return reply('Method not allowed', 405);
  const body = await readBody(request, 1024 * 1024);
  if (body instanceof Response) return body;
  try {
    const o = JSON.parse(new TextDecoder().decode(body));
    if (!o || typeof o !== 'object' || Array.isArray(o)) throw new Error('shape');
  } catch {
    return reply('Bad JSON', 400);
  }
  await env.INBOX.put('receipts.json', body);
  return reply('', 201);
}

// Monthly limits: { category: [limit, rev] }. The higher rev wins for each category, and limit 0 means removed.
function cleanBudgets(text) {
  try {
    const o = JSON.parse(text);
    if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
    const list = Object.entries(o);
    const ok = list.length <= 200 && list.every(([c, v]) => c.length > 0 && c.length <= 60 && !/[\u0000-\u001f]/.test(c) &&
      Array.isArray(v) && v.length === 2 && v.every(Number.isSafeInteger) && v[0] >= 0 && v[0] <= 1000000 && v[1] > 0);
    return ok ? new Map(list) : null;
  } catch {
    return null;
  }
}

async function budgets(request, env) {
  const stored = (await env.INBOX.get('budgets.json')) || '{}';
  if (request.method === 'GET') return reply(stored, 200, 'application/json');
  if (request.method !== 'PUT') return reply('Method not allowed', 405);
  const body = await readBody(request, 32 * 1024);
  if (body instanceof Response) return body;
  const sent = cleanBudgets(new TextDecoder().decode(body));
  if (!sent) return reply('Bad budgets', 400);
  // Merge, so a device that has not seen the latest limits cannot undo them.
  const all = cleanBudgets(stored) || new Map();
  for (const [c, v] of sent) if (!(all.get(c)?.[1] >= v[1])) all.set(c, v);
  const merged = JSON.stringify(Object.fromEntries(all));
  if (merged !== stored) await env.INBOX.put('budgets.json', merged);
  return reply(merged, 200, 'application/json');
}

// Returns the record with only the known fields, or null when anything is off.
function cleanEntry(body) {
  try {
    const o = JSON.parse(new TextDecoder().decode(body));
    if (o.deleted === true) return { deleted: true };
    const desc = String(o.desc).trim(), day = new Date(o.date + 'T00:00:00Z');
    const ok = /^20[0-9]{2}-[0-9]{2}-[0-9]{2}$/.test(o.date) && day.toISOString().slice(0, 10) === o.date &&
      typeof o.amount === 'number' && o.amount >= 0.01 && o.amount <= 1000000 &&
      typeof o.desc === 'string' && desc.length > 0 && desc.length <= 80 && !/[\u0000-\u001f]/.test(desc) &&
      !/(?<![0-9])[0-9]{6}-[0-9]{2}-[0-9]{4}(?![0-9])/.test(desc) &&   // an IC number would also block publishing
      typeof o.cat === 'string' && o.cat.length > 0 && o.cat.length <= 60 && (o.pay === 'cash' || o.pay === 'bank');
    return ok ? { date: o.date, amount: Math.round(o.amount * 100) / 100, desc, cat: o.cat, pay: o.pay } : null;
  } catch {
    return null;
  }
}

async function putEntry(request, env, name) {
  if (request.method !== 'PUT') return reply('Method not allowed', 405);
  const body = await readBody(request, 2048);
  if (body instanceof Response) return body;
  const entry = cleanEntry(body);
  if (!entry) return reply('Bad entry', 400);
  // The metadata copy lets one list call return every record.
  await env.INBOX.put('entry/' + name, JSON.stringify(entry), { metadata: entry });
  return reply('', 201);
}

// Loaded by every page as a script, so the figures are right on the first paint. Refused to other sites.
async function entriesScript(request, env) {
  if (request.method !== 'GET') return reply('Method not allowed', 405);
  if (request.headers.get('Sec-Fetch-Site') !== 'same-origin') return reply('Forbidden', 403);
  const latest = new Map();
  let cursor;
  do {
    const page = await env.INBOX.list({ prefix: 'entry/', cursor });
    for (const k of page.keys) {
      const [id, rev] = k.name.slice(6).split('.');
      if (k.metadata && !(latest.get(id)?.rev > Number(rev))) latest.set(id, { ...k.metadata, id, rev: Number(rev) });
    }
    cursor = page.list_complete === false ? page.cursor : undefined;
  } while (cursor);
  const r = reply('window.FT_ENTRIES=' + JSON.stringify([...latest.values()]).replace(/</g, '\\u003c') + ';', 200, 'text/javascript; charset=utf-8');
  r.headers.set('Cross-Origin-Resource-Policy', 'same-origin');
  return r;
}

const RECEIPT_PAGE = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>This receipt is kept on the PC</title><body style="font:16px/1.5 system-ui;max-width:32rem;margin:4rem auto;padding:0 1rem">
<h1 style="font-size:1.25rem">This receipt is kept on the PC</h1>
<p>Receipts that show an IC or account number, and payslips or statements, are not put online. Open the dashboard on the PC to view this one.</p>
<p lang="ms">Resit yang ada nombor IC atau nombor akaun, slip gaji dan penyata tak dihantar ke dalam talian. Buka dashboard di PC untuk lihat resit ini.</p>`;

async function receipt(request, env, path) {
  const file = RECEIPT.test(path) && await env.ASSETS.fetch(request);
  if (!file || file.status === 404) return reply(RECEIPT_PAGE, 404, 'text/html; charset=utf-8');
  const out = new Response(file.body, file);
  // No content policy here, as in nginx.conf: it can break the browser's own PDF viewer.
  for (const [k, v] of Object.entries(HEADERS)) if (k !== 'Content-Security-Policy') out.headers.set(k, v);
  return out;
}

export default {
  async fetch(request, env) {
    if (!(await signedIn(request, env))) return reply('Forbidden', 403);
    const url = new URL(request.url), path = url.pathname;
    if (path === '/api/receipts.json') return receiptTicks(request, env);
    if (path === '/api/budgets.json') return budgets(request, env);
    let m = UPLOAD.exec(path);
    if (m) return putOnce(request, env, 'upload/' + m[1], 25 * 1024 * 1024);
    m = SUGGEST.exec(path);
    if (m) return putOnce(request, env, 'suggest/' + m[1], 4096);
    if (path === '/api/entries.js') return entriesScript(request, env);
    m = ENTRY.exec(path);
    if (m) return putEntry(request, env, m[1]);
    if (request.method !== 'GET' && request.method !== 'HEAD') return reply('Method not allowed', 405);
    if (path.startsWith('/receipts/')) return receipt(request, env, path);
    if (path === '/') url.pathname = '/index.html';
    const asset = await env.ASSETS.fetch(new Request(url, request));
    const out = new Response(asset.body, asset);
    for (const [k, v] of Object.entries(HEADERS)) out.headers.set(k, v);
    const keep = asset.ok && KEEP.exec(path);
    if (keep) out.headers.set('Cache-Control', keep[1] ? 'private, max-age=31536000, immutable' : 'private, max-age=2592000');
    if (path.endsWith('.webmanifest')) out.headers.set('Content-Type', 'application/manifest+json');
    return out;
  },
};
