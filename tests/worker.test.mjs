// Runs the Worker with in-memory storage and a throwaway signing key. No network, no account.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../deploy/cloudflare/worker.js', import.meta.url), 'utf8');
const worker = (await import('data:text/javascript,' + encodeURIComponent(src))).default;

const TEAM = 'https://team.example.com', AUD = 'test-aud';
const ALG = { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' };
const good = await crypto.subtle.generateKey(ALG, true, ['sign', 'verify']);
const other = await crypto.subtle.generateKey(ALG, true, ['sign', 'verify']);
const jwk = { ...(await crypto.subtle.exportKey('jwk', good.publicKey)), kid: 'k1' };
globalThis.fetch = async (u) => {
  assert.equal(u, TEAM + '/cdn-cgi/access/certs');
  return new Response(JSON.stringify({ keys: [jwk] }));
};
const b64 = (x) => Buffer.from(x).toString('base64url');
async function token(claims = {}, key = good, head = {}) {
  const now = Math.floor(Date.now() / 1000);
  const body = b64(JSON.stringify({ alg: 'RS256', kid: 'k1', ...head })) + '.' +
    b64(JSON.stringify({ iss: TEAM, aud: [AUD], exp: now + 600, nbf: now, ...claims }));
  return body + '.' + b64(new Uint8Array(await crypto.subtle.sign(ALG.name, key.privateKey, new TextEncoder().encode(body))));
}
function makeEnv(vars = {}) {
  const store = new Map();
  return { TEAM_DOMAIN: TEAM, POLICY_AUD: AUD, store, ...vars,
    ASSETS: { fetch: async (r) => new Response('asset ' + new URL(r.url).pathname) },
    INBOX: {
      get: async (k) => (store.has(k) ? new TextDecoder().decode(store.get(k)) : null),
      put: async (k, v) => void store.set(k, v),
      list: async ({ prefix, limit }) => ({ keys: [...store.keys()].filter((k) => k.startsWith(prefix)).sort().slice(0, limit).map((name) => ({ name })) }),
    } };
}
const valid = await token();
const call = (env, path, init = {}, t = valid) =>
  worker.fetch(new Request('https://fin.test' + path, { ...init, headers: { ...(t && { 'Cf-Access-Jwt-Assertion': t }), ...init.headers } }), env);
const put = (body) => ({ method: 'PUT', body, headers: { 'X-FT': '1' } });

test('refuses every request without a valid login', async () => {
  const now = Math.floor(Date.now() / 1000), env = makeEnv(), [h, , s] = valid.split('.');
  const forged = h + '.' + b64(JSON.stringify({ iss: TEAM, aud: [AUD], exp: now + 9999 })) + '.' + s;
  const bad = { none: '', junk: 'a.b.c', forged, expired: await token({ exp: now - 1 }), noExpiry: await token({ exp: undefined }),
    early: await token({ nbf: now + 900 }), audience: await token({ aud: ['x'] }), issuer: await token({ iss: 'https://evil.example' }),
    wrongKey: await token({}, other), unknownKid: await token({}, good, { kid: 'k2' }), algNone: await token({}, good, { alg: 'none' }) };
  for (const [why, t] of Object.entries(bad)) {
    for (const path of ['/', '/tax.html', '/api/receipts.json', '/receipts/2026/a.pdf']) assert.equal((await call(env, path, {}, t)).status, 403, why + path);
    assert.equal((await call(env, '/api/upload/a.pdf', put('x'), t)).status, 403, why);
  }
  assert.equal(env.store.size, 0);
});
test('refuses everything until the login is configured', async () => {
  for (const v of [{ TEAM_DOMAIN: '' }, { POLICY_AUD: '' }]) assert.equal((await call(makeEnv(v), '/')).status, 403);
});
test('serves pages with the security headers', async () => {
  const r = await call(makeEnv(), '/');
  assert.equal(await r.text(), 'asset /index.html');
  assert.equal(r.headers.get('Cache-Control'), 'no-store, private');
  assert.ok(r.headers.get('Content-Security-Policy'));
  assert.equal((await call(makeEnv(), '/manifest.webmanifest')).headers.get('Content-Type'), 'application/manifest+json');
  assert.equal((await call(makeEnv(), '/', { method: 'POST', body: 'x' })).status, 405);
});
test('upload: stored once, never overwritten, never readable', async () => {
  const env = makeEnv();
  assert.equal((await call(env, '/api/upload/a.pdf', put('one'))).status, 201);
  assert.equal((await call(env, '/api/upload/a.pdf', put('two'))).status, 409);
  assert.equal(new TextDecoder().decode(env.store.get('upload/a.pdf')), 'one');
  assert.equal((await call(env, '/api/upload/a.pdf')).status, 405);
  assert.equal((await call(env, '/api/upload/b.pdf', { method: 'PUT', body: 'x' })).status, 403);
  assert.equal((await call(env, '/api/upload/b.pdf', put(''))).status, 400);
  assert.equal((await call(env, '/api/upload/b.pdf', put(new Uint8Array(25 * 1024 * 1024 + 1)))).status, 413);
  for (const n of ['x.exe', '..%2Fx.pdf', 'a/b.pdf']) assert.equal((await call(env, '/api/upload/' + n, put('x'))).status, 405, n);
  assert.equal(env.store.size, 1);
});
test('suggestions are limited to 4 KB', async () => {
  const env = makeEnv(), p = '/api/suggest/sg-20270101-120000-abcd.json';
  assert.equal((await call(env, p, put('x'.repeat(4097)))).status, 413);
  assert.equal((await call(env, p, put('{}'))).status, 201);
});
test('receipt ticks round-trip and reject anything but an object', async () => {
  const env = makeEnv(), p = '/api/receipts.json';
  assert.deepEqual(await (await call(env, p)).json(), {});
  for (const b of ['[]', 'null', '{']) assert.equal((await call(env, p, put(b))).status, 400);
  assert.equal((await call(env, p, put('{"a":1}'))).status, 201);
  assert.deepEqual(await (await call(env, p)).json(), { a: 1 });
});
test('receipt files are explained, not served', async () => {
  const r = await call(makeEnv(), '/receipts/2026/a.pdf');
  assert.equal(r.status, 404);
  assert.match(await r.text(), /kept on the PC/);
});
