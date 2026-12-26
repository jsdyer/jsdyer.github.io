import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {missingKind} from '../../assets/missing-page.mjs';
import {classify} from './labels.mjs';
import {assets, browserTools, mergedRoots, companions, originals} from './inventory.mjs';
import {summarizeBrowser} from './browser.mjs';
import {advance, FIRST} from './history.mjs';
import {ingest} from './behaviour.mjs';

const moved = JSON.parse(readFileSync(new URL('../../data/unlisted-tools.json', import.meta.url)))
  .filter(entry => Object.hasOwn(entry, 'parent'));

test('only public browser routes are eligible for attribution', () => {
  const tools = JSON.parse(readFileSync(new URL('../../data/tools.json', import.meta.url)));
  const listed=tools.filter(t => t.access === 'browser');
  assert.deepEqual(browserTools, new Set([...listed, ...moved].map(t => t.id)));
  assert.deepEqual(mergedRoots, new Set(moved.map(t => '/' + t.parent + '/' + t.id)));
  for (const id of browserTools) {
    assert.equal(classify('/' + id, null).tool, id);
    assert.equal(classify('/' + id + '/sub/page/', null).tool, id);
  }
  for (const path of ['/', '/admin/', '/unknown/?id=recallradar', '/spectrumatlas.fake/', '/private/carecompass/x']) {
    assert.equal(classify(path, '').tool, null);
  }
});

test('merged pages, resources and browser performance retain each historical ID exactly once', () => {
  for (const {parent,id} of moved) {
    const nested='/'+parent+'/'+id, legacy='/'+id;
    for (const suffix of ['', '/', '/index.html', '/app.mjs', '/data/PRIVATE.json?secret', '/topics/one/']) {
      const result=classify(nested+suffix,'Googlebot',200);
      assert.deepEqual(result, classify(legacy+suffix,'Googlebot',200));
      assert.equal(result.tool, id);
      assert.doesNotMatch(JSON.stringify(result), /PRIVATE|secret/);
    }
    const expectedParent = parent === 'directory' ? null : parent;
    assert.equal(classify(nested+'-other/', '', 200).tool, expectedParent);
    assert.equal(classify('/'+parent+'/other/'+id+'/', '', 200).tool, expectedParent);
    assert.equal(classify(nested+'/%2e%2e/app.js', '', 200).tool, null);
    assert.equal(classify('/'+parent+'%2f'+id+'/', '', 200).tool, null);
    const paths=[legacy+'/', nested+'/', nested+'/index.html', nested+'/private/', nested+'/?secret'];
    const loads=paths.map(requestPath=>({requestPath,refererHost:'google.ca',n:1}));
    const vitals=paths.map(requestPath=>({requestPath,n:4,lcp:1000,inp:2000}));
    const report=summarizeBrowser(FIRST, FIRST, loads, vitals);
    assert.deepEqual(report.tools.map(t=>[t.tool,t.views,t.samples]),[[id,3,12]]);

    const from=Date.parse('2026-12-26T00:00:00Z'), end=from+60000;
    const rows=paths.slice(0,3).map(clientRequestPath=>({
      dimensions:{clientRequestPath,datetimeMinute:new Date(from).toISOString(),userAgent:'Googlebot',
        edgeResponseStatus:200,clientRequestHTTPMethodName:'GET',cacheStatus:'hit',clientCountryName:'CA'},
      sum:{edgeResponseBytes:80},avg:{sampleInterval:1},count:1}));
    const day=advance(null,from,end,rows);
    assert.deepEqual(day.tools.map(t=>[t.tool,t.requests]), [[id,3]]);
    assert.deepEqual(day.discovery.map(t=>[t.label,t.requests]), [['Tool front page',3]]);
    const record={day:'2026-12-26',bots:{},additions:{[id]:from,[parent]:from}};
    ingest(record,rows.slice(1),from,end);
    assert.deepEqual(record.bots.Googlebot.tools,{[id]:{requests:2,at:0}});
  }
});

test('a real HTTP status controls missing-path classification using the same groups as the page', () => {
  for (const path of ['/.env', '/%2ehtpasswd', '/x/database.ini', '/backups/x', '/.git/config',
    '/wp-login.php', '/api/x', '/old.asp', '/login', '/.well-known/other', '/hidden/.vscode/',
    '/index.html', '/there', '/a.json', '/images/private.svg', '/x/%ff', '/.SECRET/../', '/x'.repeat(5000)]) {
    assert.equal(classify(path, '', 404).kind, missingKind(path));
    assert.equal(classify(path, '', 200).kind, null);
  }
  assert.equal(classify('/.env', null).kind, 'config');
  assert.equal(classify('/broken-link', null).kind, 'page');
  assert.equal(classify(undefined, null).kind, 'malformed');
});

test('each watched path maps to a stable label with no query, fragment, build hash or partition', () => {
  for (const path of originals) {
    const result = classify(path + '?user=private#secret', 'GPTBot/1.0', 206);
    assert.equal(result.watched, true);
    assert.equal(result.file, path);
    assert.equal(result.tool, path.split('/')[1]);
    assert.equal(result.family, 'GPTBot');
  }
  for (const pattern of companions) {
    const path = pattern.replace('library/*/*.', 'library/67793422f601/b227.')
      .replace('stations/*.', 'stations/CYVR.').replace('months/*.', 'months/2026-12.')
      .replace('search-*.', 'search-a9f90b810b7f687a07b3.').replace('.*.', '.abcd123456789abc.');
    const result = classify(path, '', 200);
    assert.equal(result.watched, true, path);
    assert.equal(result.file, pattern, path);
    if (path !== pattern) assert.equal(classify(pattern, '', 404).watched, false);
  }
  for (const path of ['/tradelicence/data/search-private.json',
    '/carecompass/data/latest.private.compact.gz', '/spectrumatlas/terrestrial-on.columns.gz.tmp',
    '/unknown/terrestrial-on.columns.gz', '/museumdrawer/library/invalid/b1.json']) {
    assert.equal(classify(path, '').watched, false);
  }
  for (const path of assets) assert.equal(classify(path, '').file, path);
});

test('untrusted names, credentials, private paths and arbitrary suffixes never become stored labels', () => {
  for (const [path, expected] of [
    ['/carecompass/PRIVATE?email=PRIVATE', null],
    ['/carecompass/PRIVATE/app.js', '/carecompass/*.js'],
    ['/carecompass/app.js?PRIVATE', '/carecompass/app.js'],
    ['/admin/PRIVATE.key', null],
    ['/private/PRIVATE.txt', '/*.txt'],
    ['/private/PRIVATE.dat', null],
    ['/private/PRIVATE.geojson', '/*.geojson'],
    ['https://PRIVATE.example/spectrumatlas/', null],
    ['/carecompass/%2e%2e/PRIVATE.csv', null],
    ['/spectrumatlas/terrestrial-on.columns.gz%3FPRIVATE', null],
    ['/spectrumatlas%2fterrestrial-on.columns.gz', null],
    ['/carecompass/%252FPRIVATE.js', null],
    ['/carecompass/%5cPRIVATE.js', null],
    ['/carecompass/%3FPRIVATE.js', null],
    ['/carecompass/%23PRIVATE.js', null],
    ['/PRIVATE?url=/carecompass/app.js', null],
    ['/PRIVATE#/carecompass/app.js', null],
  ]) {
    for (const status of [200, 404]) {
      const result = classify(path, 'PRIVATE/1.0 (https://example.org/GPTBot)', status);
      assert.equal(result.file, expected);
      assert.equal(result.family, null);
      assert(!JSON.stringify(result).includes('PRIVATE'));
    }
  }
});

test('declared crawler labels are separate from verification or evidence of a person', () => {
  for (const [agent, family] of [
    ['Googlebot-Image/1.0', 'Googlebot'], ['bingbot/2.0', 'Bingbot'], ['ChatGPT-User/1.0', 'ChatGPT-User'],
    ['Claude-SearchBot/1.0', 'Claude-SearchBot'], ['Amzn-SearchBot/1.0', 'Amzn-SearchBot'],
    ['curl/8.4.2 (compatible; OAI-SearchBot/1.0)', 'OAI-SearchBot'], ['NewBot/3', 'Other crawler'],
    ['Mozilla/5.0 (compatible; ShapBot/1.0)', 'ShapBot'], ['shapbot', 'ShapBot'],
    ['CoolCodeCheck/1.0 HeadlessChrome/159.0', 'CoolCode checks'],
    ['CoolCode catalogue dates/1.0', 'CoolCode checks'], ['CoolCode catalogue link audit/1.0','CoolCode checks'],
    ['CoolCode delivery check (+https://coolcode.ca/)', 'CoolCode checks'],
    ['CoolCode-Publication-Check/1.0','CoolCode checks'], ['CoolCode',null],
    ['Mozilla/5.0 https://example.com/CoolCodeCheck/1.0',null], ['CoolCode delivery checklist',null],
    ['URL https://example.org/ShapBot', null], ['ShapBotUser', null],
    ['Go-http-client/1.1', 'Script'], ['HeadlessChrome/158.0', 'Headless browser'], ['CUBOT X20', null],
    ['Mozilla/5.0 Chrome/158.0 Safari/537.36', null], ['https://example.org/Googlebot', null],
    ['', null], [null, null],
  ]) assert.equal(classify('/robots.txt', agent, 200).family, family, agent);
});

test('new products in the private agent vocabulary need a matching HTTP decision', () => {
  const source = readFileSync(new URL('../cloudflare-visitor/agent-label.js', import.meta.url), 'utf8');
  const products = source.split('\x60')[1].trim().split(/\s+/);
  const unclassified = products.filter(name => !classify('/', name + '/1.0', 200).family);
  assert.deepEqual(unclassified, ['Edge', 'Opera', 'SamsungBrowser', 'Firefox', 'Chromium', 'Chrome', 'Safari']);
});
