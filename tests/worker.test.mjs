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
  const store = new Map(), meta = new Map();
  return { TEAM_DOMAIN: TEAM, POLICY_AUD: AUD, store, ...vars,
    ASSETS: { fetch: async (r) => new Response('asset ' + new URL(r.url).pathname) },
    INBOX: {
      get: async (k) => (store.has(k) ? Buffer.from(store.get(k)).toString() : null),
      put: async (k, v, o) => { store.set(k, v); meta.set(k, o?.metadata); },
      // Two keys a page when no limit is given, so paging is exercised.
      list: async ({ prefix, limit, cursor = 0 }) => {
        const names = [...store.keys()].filter((k) => k.startsWith(prefix)).sort(), end = cursor + (limit || 2);
        return { keys: names.slice(cursor, end).map((name) => ({ name, metadata: meta.get(name) })), list_complete: end >= names.length, cursor: end };
      },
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
test('only code, fonts and the map library may be kept by the browser', async () => {
  const cache = async (p, env = makeEnv()) => (await call(env, p)).headers.get('Cache-Control');
  assert.equal(await cache('/assets/app.0123456789ab.js'), 'private, max-age=31536000, immutable');
  assert.equal(await cache('/fonts/a.woff2'), 'private, max-age=2592000');
  for (const p of ['/index.html', '/tax.html', '/sw.js', '/assets', '/x/assets/a.js', '/api/receipts.json']) assert.equal(await cache(p), 'no-store, private', p);
  const missing = { ...makeEnv(), ASSETS: { fetch: async () => new Response('', { status: 404 }) } };
  assert.equal(await cache('/assets/gone.js', missing), 'no-store, private');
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
test('monthly limits: the newest limit of each category wins, and a stale device cannot undo it', async () => {
  const env = makeEnv(), p = '/api/budgets.json', send = async (o) => (await call(env, p, put(JSON.stringify(o)))).json();
  assert.deepEqual(await (await call(env, p)).json(), {});
  assert.deepEqual(await send({ Food: [300, 10], Toll: [100, 10] }), { Food: [300, 10], Toll: [100, 10] });
  assert.deepEqual(await send({ Food: [999, 9], Toll: [0, 11], Fuel: [200, 5] }), { Food: [300, 10], Toll: [0, 11], Fuel: [200, 5] });
  assert.deepEqual((await send({ Food: [1, 10] })).Food, [300, 10]);
  assert.deepEqual(await (await call(env, p)).json(), { Food: [300, 10], Toll: [0, 11], Fuel: [200, 5] });
});
test('monthly limits refuse bad input, other sites and visitors without a login', async () => {
  const env = makeEnv(), p = '/api/budgets.json';
  const bad = [[], null, 5, { Food: 300 }, { Food: [300] }, { Food: [-1, 1] }, { Food: [1.5, 1] }, { Food: ['1', 1] }, { Food: [1000001, 1] },
    { Food: [1, 0] }, { '': [1, 1] }, { ['x'.repeat(61)]: [1, 1] }, { 'a\nb': [1, 1] }];
  for (const b of bad) assert.equal((await call(env, p, put(JSON.stringify(b)))).status, 400, JSON.stringify(b));
  assert.equal((await call(env, p, put('{'))).status, 400);
  assert.equal((await call(env, p, put(' '.repeat(32 * 1024 + 1)))).status, 413);
  assert.equal((await call(env, p, { method: 'PUT', body: '{}' })).status, 403);
  assert.equal((await call(env, p, { method: 'DELETE' })).status, 405);
  assert.equal((await call(env, p, {}, '')).status, 403);
  assert.equal(env.store.size, 0);
});
test('published receipts open without the page policy; the rest are explained', async () => {
  const r = await call(makeEnv(), '/receipts/2026/a.pdf');
  assert.equal(await r.text(), 'asset /receipts/2026/a.pdf');
  assert.equal(r.headers.get('Cache-Control'), 'no-store, private');
  assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
  assert.equal(r.headers.get('Content-Security-Policy'), null);
  const held = { ...makeEnv(), ASSETS: { fetch: async () => new Response('', { status: 404 }) } };
  for (const [env, p] of [[held, '/receipts/2026/a.pdf'], [makeEnv(), '/receipts/index.json'], [makeEnv(), '/receipts/2026/a.html'], [makeEnv(), '/receipts/2026/x/a.pdf']]) {
    const no = await call(env, p);
    assert.equal(no.status, 404, p);
    assert.match(await no.text(), /kept on the PC/);
  }
  assert.equal((await call(makeEnv(), '/receipts/2026/a.pdf', { method: 'POST', body: 'x' })).status, 405);
});
const ID = (n) => 'en-2027010112000' + n + '-abcdef', own = { headers: { 'Sec-Fetch-Site': 'same-origin' } };
const good1 = { date: '2027-01-01', amount: 12.5, desc: 'Rice </script>', cat: 'Groceries', pay: 'cash' };
const entries = async (env) => JSON.parse((await (await call(env, '/api/entries.js', own)).text()).replace(/^window.FT_ENTRIES=|;$/g, ''));
test('typed spending: the newest record of each id wins, across pages of the list', async () => {
  const env = makeEnv(), put1 = (n, rev, o) => call(env, `/api/entries/${ID(n)}.${rev}.json`, put(JSON.stringify(o)));
  for (const n of [1, 2, 3]) assert.equal((await put1(n, 1798700000000, good1)).status, 201);   // ok-acct
  assert.equal((await put1(1, 1798700000009, { ...good1, amount: 3, extra: 'x' })).status, 201);   // ok-acct
  assert.equal((await put1(2, 1798700000005, { deleted: true })).status, 201);   // ok-acct
  const got = Object.fromEntries((await entries(env)).map((e) => [e.id, e]));
  assert.deepEqual(got[ID(1)], { ...good1, amount: 3, id: ID(1), rev: 1798700000009 });   // ok-acct
  assert.equal(got[ID(2)].deleted, true);
  assert.equal(got[ID(3)].amount, 12.5);
});
test('typed spending is only readable by our own pages and cannot break out of the script', async () => {
  const env = makeEnv();
  await call(env, `/api/entries/${ID(1)}.1798700000000.json`, put(JSON.stringify(good1)));   // ok-acct
  for (const h of [{}, { headers: { 'Sec-Fetch-Site': 'cross-site' } }]) assert.equal((await call(env, '/api/entries.js', h)).status, 403);
  assert.equal((await call(env, '/api/entries.js', own, '')).status, 403);
  assert.ok(!(await (await call(env, '/api/entries.js', own)).text()).includes('<'));
});
test('typed spending refuses bad input', async () => {
  const env = makeEnv(), p = `/api/entries/${ID(1)}.1798700000000.json`;   // ok-acct
  const bad = [{ date: '2027-02-30' }, { date: 'x' }, { amount: 0 }, { amount: -5 }, { amount: '5' }, { amount: 2e6 }, { desc: ' ' }, { desc: 'x'.repeat(81) },
    { desc: 'a\nb' }, { desc: ['000000', '00', '0000'].join('-') }, { desc: 5 }, { cat: '' }, { pay: 'x' }];
  for (const b of bad) assert.equal((await call(env, p, put(JSON.stringify({ ...good1, ...b })))).status, 400, JSON.stringify(b));
  assert.equal((await call(env, p, put('null'))).status, 400);
  assert.equal((await call(env, p, { method: 'PUT', body: JSON.stringify(good1) })).status, 403);
  assert.equal((await call(env, '/api/entries/en-1.2.json', put('{}'))).status, 405);
  assert.equal(env.store.size, 0);
});
