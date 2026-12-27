import test from 'node:test';
import { gzipSync, gunzipSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFile } from 'node:fs/promises';

const code = await readFile(
  new URL('../services/cloudflare-visitor/worker.js', import.meta.url),
);
const { default: worker } = await import(
  'data:text/javascript;base64,' + code.toString('base64')
);
const origin = 'https://coolcode.ca',
  auth = 'Bearer test-owner-credential';
const github = 'https://api.github.com/';
function setup(t) {
  const db = new DatabaseSync(':memory:');
  t.after(() => db.close());
  const DB = {
    prepare(sql) {
      let values = [];
      return {
        bind(...args) {
          values = args;
          return this;
        },
        async first() {
          return db.prepare(sql).get(...values);
        },
        async run() {
          return db.prepare(sql).run(...values);
        },
      };
    },
    async batch(commands) {
      for (const command of commands) await command.run();
    },
  };
  const calls = [],
    state = { id: 911357, status: 200 };
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    calls.push({ url, init });
    if (url === github + 'user')
      return Response.json(
        { id: state.id },
        { status: init.headers.Authorization === auth ? state.status : 401 },
      );
    if (url.includes('/reports/url-inspection.json.gz'))
      return new Response(gzipSync('{"schema":1}'), {headers:{'Set-Cookie':'never-pass=true'}});
    if (url.includes('/reports/inventory.json') && state.refusal)
      return new Response('private-reason',{status:403,headers:state.refusal});
    if (url.endsWith('/traffic/popular/referrers')) return Response.json([
      {referrer:'Google', count:5, uniques:3},
      {referrer:'mail.example.ca', count:3, uniques:2},
      {referrer:'smallsite.ca', count:2, uniques:1},
      {referrer:'https://sensitive.ca/private?query', count:3, uniques:1},
    ]);
    return Response.json({ ok: true });
  });
  const ADMIN_METRICS = {
    async fetch(req) {
      return Response.json({
        authorized: req.headers.get('Authorization') === auth,
      });
    },
  };
  const request = (path, cookie = '', method = 'GET', headers = {}, payload) =>
    worker.fetch(
      new Request('https://collector.test/admin/' + path, {
        headers: {
          Origin: origin,
          Cookie: cookie,
          'X-CoolCode-Session': '1',
          ...headers,
        },
        method,
        body: payload && JSON.stringify(payload),
      }),
      { DB, ADMIN_METRICS },
    );
  const login = async (cookie) => {
    const r = await request('session', cookie, 'POST', { Authorization: auth });
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('Cache-Control'), 'no-store');
    const value = r.headers.get('Set-Cookie');
    for (const bit of [
      'Max-Age=2592000',
      'Path=/',
      'Secure',
      'HttpOnly',
      'SameSite=None',
      'Partitioned',
    ])
      assert.ok(value.includes(bit));
    assert.match(value, /^__Host-cc_owner=[0-9a-f]{64};/);
    const body = await r.json();
    assert.deepEqual(Object.keys(body), ['expires']);
    return value.split(';')[0];
  };
  return { db, calls, state, request, login };
}
test('saved login keeps only encrypted authorization, rotates, and revokes on logout', async (t) => {
  const { request, login, db } = setup(t);
  assert.equal(
    (await request('saved/featured', '__Host-cc_owner=' + '0'.repeat(64)))
      .status,
    401,
  );
  const first = await login();
  const row = db.prepare('SELECT * FROM owner_sessions').get();
  assert.ok(!JSON.stringify(row).includes(first.split('=')[1]));
  assert.ok(!JSON.stringify(row).includes(auth));
  assert.ok(!row.sealed.includes(Buffer.from(auth).toString('hex')));
  const cookie = await login(first);
  assert.notEqual(first, cookie);
  assert.equal((await request('saved/featured', first)).status, 401);
  assert.equal((await request('saved/featured', cookie)).status, 200);
  const logout = await request('session', cookie, 'DELETE');
  assert.equal(logout.status, 204);
  assert.match(logout.headers.get('Set-Cookie'), /Max-Age=0/);
  assert.equal((await request('saved/featured', cookie)).status, 401);
  assert.equal(db.prepare('SELECT count(*) n FROM owner_sessions').get().n, 0);
});
test('exact origin, explicit header, owner verification, expiration and authenticated expiry', async (t) => {
  const { request, login, db, state } = setup(t);
  const pre = await request('session', '', 'OPTIONS');
  assert.equal(pre.headers.get('Access-Control-Allow-Origin'), origin);
  assert.equal(pre.headers.get('Access-Control-Allow-Credentials'), 'true');
  assert.match(pre.headers.get('Access-Control-Allow-Methods'), /DELETE/);
  assert.match(
    pre.headers.get('Access-Control-Allow-Headers'),
    /X-CoolCode-Session/,
  );
  state.id = 42;
  assert.equal(
    (await request('session', '', 'POST', { Authorization: auth })).status,
    403,
  );
  state.id = 911357;
  const cookie = await login();
  for (const headers of [
    { Origin: '' },
    { Origin: 'https://other.test' },
    { 'X-CoolCode-Session': '' },
  ]) {
    assert.equal(
      (await request('saved/check', cookie, 'POST', headers)).status,
      403,
    );
    assert.equal(
      (await request('session', cookie, 'DELETE', headers)).status,
      403,
    );
  }
  assert.equal(
    (await request('stats', cookie, 'GET', { 'X-CoolCode-Session': '' }))
      .status,
    401,
  );
  state.status = 503;
  assert.equal((await request('saved/featured', cookie)).status, 503);
  state.status = 401;
  assert.equal((await request('saved/featured', cookie)).status, 401);
  state.status = 200;
  assert.equal((await request('saved/featured', cookie)).status, 401);
  const next = await login();
  db.exec('UPDATE owner_sessions SET expires=expires+1');
  assert.equal((await request('saved/featured', next)).status, 401);
  db.exec('UPDATE owner_sessions SET expires=0');
  assert.equal((await request('saved/featured', next)).status, 401);
});
test('saved dashboard restricts every upstream action to its intended destination and content', async (t) => {
  const { request, login, calls } = setup(t),
    cookie = await login();
  assert.equal(
    (await request('saved/traffic/planehere/views', cookie)).status,
    200,
  );
  assert.equal(
    calls.at(-1).url,
    github + 'repos/jsdyer/planehere/traffic/views',
  );
  assert.equal(calls.at(-1).init.redirect, 'manual');
  assert.equal(calls.at(-1).init.headers.Authorization, auth);
  assert.equal(
    (await request('saved/traffic/evil%2Fpath/views', cookie)).status,
    404,
  );
  assert.equal(
    (await request('saved/check', cookie, 'POST', {}, { ref: 'evil' })).status,
    200,
  );
  assert.deepEqual(JSON.parse(calls.at(-1).init.body), { ref: 'main' });
  assert.deepEqual(await (await request('saved/metrics', cookie)).json(), {
    authorized: true,
  });
  const lineup = JSON.parse(
    await readFile(new URL('../data/featured.json', import.meta.url)),
  );
  const save = (config) =>
    request(
      'saved/featured',
      cookie,
      'POST',
      {},
      {
        sha: 'a'.repeat(40),
        branch: 'evil',
        content: btoa(JSON.stringify(config)),
      },
    );
  assert.equal((await save({ ...lineup, a: [] })).status, 400);
  assert.equal((await save({ ...lineup, extra: 'discard' })).status, 200);
  const put = calls.at(-1);
  assert.equal(
    put.url,
    github + 'repos/jsdyer/jsdyer.github.io/contents/data/featured.json',
  );
  assert.equal(put.init.method, 'PUT');
  const body = JSON.parse(put.init.body);
  assert.equal(body.branch, 'main');
  assert.deepEqual(JSON.parse(atob(body.content)), lineup);
});

test('credential inventory reads one private summary with a validated owner session only', async (t) => {
  const { request, login, calls } = setup(t);
  const path = 'saved/credential-inventory';
  assert.equal((await request(path)).status, 401);
  const cookie = await login();
  const res = await request(path, cookie);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('Cache-Control'), 'no-store');
  const { url, init } = calls.at(-1);
  assert.equal(url, github + 'repos/jsdyer/coolcode-admin/contents/reports/inventory.json?ref=main');
  assert.equal(init.method, 'GET');
  assert.equal(init.cache, 'no-store');
  assert.equal(init.redirect, 'manual');
  assert.equal(init.headers.Accept, 'application/vnd.github.raw+json');
  assert.equal(init.headers.Authorization, auth);
  assert.equal((await request(path + '/register.json', cookie)).status, 404);
  assert.ok([404,405].includes((await request(path, cookie, 'POST')).status));
  assert.equal(calls.filter(c => c.url.includes('coolcode-admin/contents/')).length, 1);
});

for (const report of ['drawer-history', 'search-console', 'url-inspection']) {
  test(report + ' reads one fixed private report only for the verified owner', async (t) => {
    const { request, login, calls, state } = setup(t);
    const path = 'saved/' + report;
    assert.equal((await request(path)).status, 401);
    const cookie = await login();
    for (const headers of [{ Origin: 'https://other.test' }, { 'X-CoolCode-Session': '' }]) {
      assert.equal((await request(path, cookie, 'GET', headers)).status, 403);
    }
    const res = await request(path + '?ref=other&file=inventory.json', cookie);
    assert.equal(res.status, 200);
    assert.equal(res.headers.get('Cache-Control'), 'no-store');
    const { url, init } = calls.at(-1);
    const extension = report === 'url-inspection' ? '.json.gz' : '.json';
    assert.equal(url, github + 'repos/jsdyer/coolcode-admin/contents/reports/' + report + extension + '?ref=main');
    if (report === 'url-inspection') {
      assert.equal(res.headers.get('Content-Type'), 'application/gzip');
      assert.equal(res.headers.has('Set-Cookie'), false);
      assert.deepEqual(JSON.parse(gunzipSync(await res.arrayBuffer())), {schema:1});
    }
    assert.equal(init.method, 'GET');
    assert.equal(init.cache, 'no-store');
    assert.equal(init.redirect, 'manual');
    assert.equal(init.headers.Accept, 'application/vnd.github.raw+json');
    assert.equal(init.headers.Authorization, auth);
    assert.equal((await request(path + '/inventory.json', cookie)).status, 404);
    assert.ok([404, 405].includes((await request(path, cookie, 'POST')).status));
    state.id = 42;
    assert.equal((await request(path, cookie)).status, 403);
    assert.equal((await request(path, cookie)).status, 401);
    assert.equal(calls.filter(c => c.url.includes('coolcode-admin/contents/')).length, 1);
  });
}


test('GitHub traffic for saved owners is restricted to catalogue repositories and reduced referral names', async t => {
  const {request, login, calls} = setup(t);
  const path = 'saved/traffic/jsdyer.github.io/referrers';
  assert.equal((await request(path)).status,401);
  const cookie = await login();
  const reply = await request(path + '?path=other', cookie);
  assert.equal(reply.status,200);
  assert.equal(reply.headers.get('cache-control'),'no-store');
  assert.deepEqual(await reply.json(),[
    {referrer:'Google', count:5}, {referrer:'example.ca', count:3}, {referrer:'', count:5},
  ]);
  const {url, init} = calls.at(-1);
  assert.equal(url, github + 'repos/jsdyer/jsdyer.github.io/traffic/popular/referrers');
  assert.equal(init.method,'GET');
  assert.equal(init.redirect,'manual');
  assert.equal(init.cache,'no-store');
  assert.ok([404,405].includes((await request(path, cookie, 'POST')).status));
  for (const invalid of ['coolcode-admin/views','coolcode-admin/referrers','rack-recipes/clones',
                         'planehere/popular/paths','planehere/referrers/paths','user%2Frepo/referrers']) {
    assert.equal((await request('saved/traffic/' + invalid,cookie)).status,404);
  }
  assert.equal(calls.filter(c=>c.url.includes('/traffic/')).length,1);
});


test('saved inventory distinguishes explicit GitHub limits from missing access without sharing upstream bodies',async t=>{
  const {request,login,state}=setup(t);
  const cookie=await login();
  for(const [headers,expected] of [[{},403],[{'x-ratelimit-remaining':'0'},429],[{'Retry-After':'25'},429]]){
    state.refusal=headers;
    const r=await request('saved/credential-inventory',cookie);
    assert.equal(r.status,expected);
    assert.doesNotMatch(await r.text(),/private-reason/);
  }
});
