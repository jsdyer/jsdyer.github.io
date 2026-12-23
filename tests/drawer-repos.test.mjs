import assert from 'node:assert/strict';
import test from 'node:test';
import {loadPublicRepos} from '../admin/drawer-repos.mjs';

const tool = name => ({source:'https://github.com/jsdyer/' + name});
const repos = [tool('alpha'), tool('beta')];
const repo = (name, extra = {}) => ({
  name, full_name:'jsdyer/' + name, private:false, visibility:'public',
  stargazers_count:0, forks_count:3, language:'Python',
  created_at:'2026-02-01T23:59:59Z', pushed_at:'2026-12-21T00:00:00Z', ...extra,
});
const signal = new AbortController().signal;
const page = Array.from({length:100}, (_, i) => repo(i ? 'other' + i : 'alpha'));

test('the drawer reads anonymous public pages and counts catalogue repositories only once', async () => {
  const catalog = [...repos, tool('Beta'), tool('jsdyer.github.io/tree/main/tools/one'),
    tool('jsdyer.github.io/tree/main/tools/two'), {source:'https://github.com/other/example'}];
  const pages = [page, [
    repo('jsdyer.github.io', {language:null, pushed_at:null}),
    repo('Beta', {stargazers_count:12, description:'unused', owner:{login:'jsdyer'}}),
  ]];
  let calls = 0;
  const result = await loadPublicRepos(catalog, signal, async (url, init) => {
    const target = new URL(url);
    assert.equal(target.origin + target.pathname, 'https://api.github.com/users/jsdyer/repos');
    assert.deepEqual(Object.fromEntries(target.searchParams), {
      type:'owner', sort:'full_name', direction:'asc', per_page:'100', page:String(++calls),
    });
    assert.deepEqual(init.headers, {Accept:'application/vnd.github+json'});
    assert.equal(init.credentials, 'omit');
    assert.equal(init.cache, 'no-store');
    assert.equal(init.referrerPolicy, 'no-referrer');
    assert.equal(init.redirect, 'error');
    return Response.json(pages.shift(), {headers:{Link:'<https://example.org>; rel="next"'}});
  });
  assert.equal(calls, 2);
  const base = {stars:0, forks:3, language:'Python', created:'2026-02-01', pushed:'2026-12-21'};
  assert.deepEqual(result, {expected:3, rows:[
    {...base, name:'alpha'}, {...base, name:'Beta', stars:12},
    {...base, name:'jsdyer.github.io', language:null, pushed:null},
  ]});
});

test('private, internal, missing visibility, wrong-owner and unrelated repos cannot enter results', async () => {
  const batch = [repo('alpha', {private:true}), repo('beta', {full_name:'another/beta'}),
    repo('alpha', {visibility:'internal'}), repo('beta', {visibility:undefined}),
    repo('alpha', {private:undefined}), repo('other')];
  assert.deepEqual(await loadPublicRepos(repos, signal, () => Response.json(batch)), {rows:[],expected:2});
  assert.deepEqual(await loadPublicRepos([], signal, () => assert.fail()), {rows:[],expected:0});
});

test('a repeated repo or failed second page never produces misleading totals', async () => {
  for (const [last, expected] of [
    [Response.json([repo('ALPHA')]), /list changed/],
    [new Response(null, {status:403, headers:{'x-ratelimit-remaining':'0'}}), /limit/],
    [new Response(null, {status:429}), /limit/],
    [new Response(null, {status:503}), /503/],
    [new Response('unreadable'), /incomplete/],
  ]) {
    const responses = [Response.json(page), last];
    await assert.rejects(loadPublicRepos(repos, signal, () => responses.shift()), expected);
  }
});

test('reject malformed response structure, dates and metrics', async () => {
  for (const batch of [null, {}, [null], [...page, repo('extra')], [repo('alpha',{created_at:'2026-02-30T00:00:00Z'})],
    [repo('alpha',{pushed_at:undefined})], [repo('alpha',{forks_count:-1})], [repo('alpha',{language:42})],
    [repo('alpha',{stargazers_count:'2'})]]) {
    await assert.rejects(loadPublicRepos(repos, signal, () => Response.json(batch)), /incomplete/);
  }
  await assert.rejects(loadPublicRepos(repos, signal, () => {throw Error('internal');}), /Could not reach GitHub/);
});

test('abort on lock before or during a request, even if the response still arrives', async () => {
  const c = new AbortController();
  let calls = 0;
  const read = (_, init) => {
    calls++;
    c.abort();
    assert.ok(init.signal.aborted);
    return Response.json(page);
  };
  await assert.rejects(loadPublicRepos(repos, c.signal, read), {name:'AbortError'});
  await assert.rejects(loadPublicRepos(repos, c.signal, read), {name:'AbortError'});
  assert.equal(calls, 1);
});

test('a never-ending public inventory has a fixed request ceiling', async () => {
  let calls = 0;
  await assert.rejects(loadPublicRepos(repos, signal, () => {
    calls++;
    return Response.json(page.slice(1).concat(repo('other0')));
  }), /page limit/);
  assert.equal(calls, 20);
});
