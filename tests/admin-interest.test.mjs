import assert from 'node:assert/strict';
import test from 'node:test';
import {dailyTraffic, genreUsage, repoFromSource, repositoryTrend, gitTraffic} from '../admin/interest.mjs';
import {repoReferrers} from '../admin/repo-referrers.mjs';

test('genres use current browser tools, preserve zeros and report tied leaders', () => {
  const catalog = ['a','b','c','d','e'].map(id => ({id,title:'Tool '+id,access:id==='e'?'install':'browser',genre:id==='d'?'Sky':'Places'}));
  const counts = ['a','b','e','retired'].map(tool => ({tool,views:3}));
  assert.deepEqual(genreUsage(catalog,counts),[
    {genre:'Places',total:6,active:2,size:3,peak:3,leaders:['a','b']},
    {genre:'Sky',total:0,active:0,size:1,peak:0,leaders:[]},
  ]);
});

test('traffic requests use only a named repository under the owner', () => {
  assert.equal(repoFromSource('https://github.com/jsdyer/jsdyer.github.io/tree/main/tools/timefold'),'jsdyer.github.io');
  assert.equal(repoFromSource('https://github.com/jsdyer/nightfinder'),'nightfinder');
  assert.equal(repoFromSource('https://example.org/jsdyer/sketch'),null);
  assert.equal(repoFromSource('https://github.com/another-owner/nightfinder'),null);
});

test('GitHub daily traffic preserves reported zero, missing days, and tied peaks', () => {
  const day = (d, count, uniques) => ({timestamp:d + 'T00:00:00Z', count, uniques});
  const result = dailyTraffic({views:[
    day('2026-11-12', 9, 2), day('2026-11-10', 9, 7), day('2026-11-14', 0, 0),
  ]}, 'views');
  assert.equal(result.peak, 9);
  assert.deepEqual(result.peakDays, ['2026-11-10','2026-11-12']);
  assert.equal(result.series.has('2026-11-11'), false);
  assert.deepEqual(result.series.get('2026-11-14'), {count:0, uniques:0});
  assert.deepEqual(dailyTraffic({views:[day('2026-11-12', 0, 0)]}, 'views').peakDays, []);
});

test('an empty GitHub series is distinct from a missing or unreadable breakdown', () => {
  assert.equal(dailyTraffic({count:4}, 'clones'), null);
  assert.equal(dailyTraffic(undefined, 'clones'), null);
  assert.equal(dailyTraffic({clones:[]}, 'clones').series.size, 0);
  const row = {timestamp:'2026-11-10T00:00:00Z', count:3, uniques:2};
  for (const rows of [[null], [row, row], [{...row, timestamp:'yesterday'}], [{...row, count:-1}]]) {
    assert.equal(dailyTraffic({clones:rows}, 'clones'), null);
  }
});


test('repository chart keeps calendar gaps, explicit zeros, partial days and failed series distinct', () => {
  const row = (d,count,uniques) => ({timestamp:'2026-12-' + d + 'T00:00:00Z',count,uniques});
  const views = dailyTraffic({views:[row(21,5,3),row(24,6,2)]},'views');
  const clones = dailyTraffic({clones:[row(23,0,0),row(24,23,11)]},'clones');
  const model = repositoryTrend(views,clones,'2026-12-24');
  assert.deepEqual(model.points.map(p=>p.values),[
    [5,3,null,null], [null,null,null,null], [null,null,0,0], [6,2,23,11],
  ]);
  assert.deepEqual(model.points.map(p=>p.partial),[false,false,false,true]);
  assert.equal(repositoryTrend(null,clones).initial,2);
  assert.equal(repositoryTrend(null,null),null);
  assert.equal(repositoryTrend(views,dailyTraffic({clones:[row(10,5,4)]},'clones')).points.length,15);
  assert.equal(repositoryTrend(views,dailyTraffic({clones:[row('01',1,1)]},'clones')),null);
  assert.equal(dailyTraffic({views:[row(10,4,5)]},'views'),null);
  assert.equal(dailyTraffic({views:[row(32,4,4)]},'views'),null);
});

test('GitHub referrers share the site domain rules and cannot reveal sparse sites or paths', () => {
  const input = [
    {referrer:'Google', count:8, uniques:6},
    {referrer:'mail.example.ca', count:2},
    {referrer:'docs.example.ca', count:1},
    {referrer:'samples.org', count:2},
    {referrer:'support internal', count:3},
    {referrer:'198.51.100.10', count:4},
    {referrer:'https://example.ca/test?name', count:8},
  ];
  const sources = repoReferrers(input);
  assert.deepEqual(sources,[{referrer:'Google', count:8},{referrer:'example.ca',count:3},{referrer:'',count:17}]);
  assert.deepEqual(repoReferrers(sources),sources);
  for (const data of [null,{},[...input,...input],[null],[{count:1}],[{referrer:'d.ca',count:-1}]])
    assert.equal(repoReferrers(data),null);
});

test('private traffic queries never send the owner token to arbitrary hosts or path selectors', async t => {
  const signal = new AbortController().signal;
  const session = {token:'mock-owner', signal};
  const requests = [];
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    requests.push({url,init});
    if (url.endsWith('/popular/referrers')) return Response.json([{referrer:'tiny.ca',count:2}]);
    if (url.endsWith('/clones')) return Response.json({count:2,uniques:4});
    return Response.json({count:5,uniques:3});
  });
  for (const [repo,metric] of [['../evil','views'],['a%2Ftest','clones'],['abc','popular/paths'],[null,'views']])
    await assert.rejects(gitTraffic(repo,metric,session,signal),/Unsupported/);
  assert.equal(requests.length,0);
  assert.deepEqual(await gitTraffic('jsdyer.github.io','views',session,signal),{count:5,uniques:3});
  assert.deepEqual(await gitTraffic('cancon-atlas','referrers',session,signal),[{referrer:'',count:2}]);
  await assert.rejects(gitTraffic('jsdyer.github.io','clones',session,signal),/unreadable/);
  assert.deepEqual(requests.map(r=>r.url),['jsdyer.github.io/traffic/views','cancon-atlas/traffic/popular/referrers',
    'jsdyer.github.io/traffic/clones'].map(p=>'https://api.github.com/repos/jsdyer/'+p));
  for (const {init} of requests) {
    assert.equal(init.cache,'no-store');
    assert.equal(init.credentials,'omit');
    assert.equal(init.redirect,'error');
    assert.equal(init.referrerPolicy,'no-referrer');
  }
});
