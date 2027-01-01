// Serves the dashboard and the three small write endpoints that nginx provides on the PC.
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

const RECEIPT_PAGE = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Receipt is on the PC</title><body style="font:16px/1.5 system-ui;max-width:32rem;margin:4rem auto;padding:0 1rem">
<h1 style="font-size:1.25rem">This receipt is kept on the PC</h1>
<p>Receipt files are not stored online. Open the dashboard on the PC to view this one.</p>
<p lang="ms">Fail resit tak disimpan dalam talian. Buka dashboard di PC untuk lihat resit ini.</p>`;

export default {
  async fetch(request, env) {
    if (!(await signedIn(request, env))) return reply('Forbidden', 403);
    const url = new URL(request.url), path = url.pathname;
    if (path === '/api/receipts.json') return receiptTicks(request, env);
    let m = UPLOAD.exec(path);
    if (m) return putOnce(request, env, 'upload/' + m[1], 25 * 1024 * 1024);
    m = SUGGEST.exec(path);
    if (m) return putOnce(request, env, 'suggest/' + m[1], 4096);
    if (path.startsWith('/receipts/')) return reply(RECEIPT_PAGE, 404, 'text/html; charset=utf-8');
    if (request.method !== 'GET' && request.method !== 'HEAD') return reply('Method not allowed', 405);
    if (path === '/') url.pathname = '/index.html';
    const asset = await env.ASSETS.fetch(new Request(url, request));
    const out = new Response(asset.body, asset);
    for (const [k, v] of Object.entries(HEADERS)) out.headers.set(k, v);
    if (path.endsWith('.webmanifest')) out.headers.set('Content-Type', 'application/manifest+json');
    return out;
  },
};
