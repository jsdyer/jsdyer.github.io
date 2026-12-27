import test from 'node:test';
import assert from 'node:assert/strict';
import {readHistory, compareHistory, trendHistory} from '../admin/search-history.mjs';

function day(date, site = [1, 10, 6]) {
  return {date, site, tools:[], queries:[], pairs:[], limited:[]};
}
function report(...days) {
  return {version:1, generated:'2027-01-31T15:17:00Z', days};
}
function fixture() {
  const a = day('2026-12-24', [1, 10, 2]);
  a.tools = [['/', 1, 8, 5], ['atlas', 1, 4, 3]];
  a.queries = [['old phrase', 1, 2, 2], ['daily', 0, 1, 6]];
  a.pairs = [['atlas', 'atlas phrase', 0, 1, 5], ['/', 'homepage only', 1, 3, 2]];
  const b = day('2026-12-25', [2, 30, 6]);
  b.tools = [['atlas', 1, 6, 8]];
  b.queries = [['daily', 2, 19, 2]];
  b.pairs = [['atlas', 'atlas phrase', 1, 4, 10]];
  b.limited = ['pairs'];
  const c = day('2026-12-26', [9999, 9999, 1]);
  c.limited = ['tools'];
  const d = day('2026-12-27', [1, 15, null]);
  d.tools = [['atlas', 0, 2, 19], ['new-tool', 1, 9, 3]];
  d.queries = [['daily', 1, 2, 1]];
  d.pairs = [['new-tool', 'atlas phrase', 1, 2, 1]];
  const e = day('2026-12-28', [0, 5, 2]);
  e.queries = [['daily', 0, 4, 7]];
  e.limited = ['queries'];
  return report(a, b, c, d, e);
}

test('The release comparison uses equal observed windows and excludes the mixed day', () => {
  const source = readHistory(fixture());
  const copy = structuredClone(source);
  const c = compareHistory(source, 28, 'release');
  assert.equal(c.waiting, false);
  assert.equal(c.length, 2);
  assert.deepEqual(c.before, {start:'2026-12-24', end:'2026-12-25', reportedDays:2,
    clicks:3, impressions:40, ctr:3/40, position:5});
  assert.deepEqual(c.after, {start:'2026-12-27', end:'2026-12-28', reportedDays:2,
    clicks:1, impressions:20, ctr:1/20, position:null});
  assert.deepEqual(c.limited, ['pairs', 'queries']);
  const daily = c.queries.find(q => q.key === 'daily');
  assert.equal(daily.before.position, (6 + 19 * 2) / 20);
  assert.equal(daily.before.ctr, 2 / 20);
  assert.equal(daily.after.position, 5);
  assert.deepEqual(source, copy);
  assert.equal(compareHistory(source, 1, 'release').after.end, '2026-12-27');
  assert.equal(compareHistory(source, 1).after.end, '2026-12-28');
});

test('Tool choice keeps the whole tool table and uses the selected page and query pairs', () => {
  const data = readHistory(fixture());
  const site = compareHistory(data, 2, 'release');
  const atlas = compareHistory(data, 2, 'release', 'atlas');
  assert.deepEqual(atlas.tools, site.tools);
  assert.equal(atlas.before.position, 6);
  assert.equal(atlas.before.ctr, 2 / 10);
  assert.equal(atlas.after.reportedDays, 1);
  assert.equal(atlas.after.clicks, 0);
  assert.equal(atlas.after.ctr, 0);
  assert.deepEqual(atlas.queries.map(q => q.key), ['atlas phrase']);
  const [query] = atlas.queries;
  assert.equal(query.before.position, 9);
  assert.equal(query.before.ctr, 1/5);
  assert.equal(query.seenBefore, true);
  assert.equal(query.seenAfter, false);
  assert.equal(query.after.clicks, null);
  assert.equal(query.after.impressions, null);
  const home = compareHistory(data, 2, 'release', '/');
  assert.equal(home.queries[0].key, 'homepage only');
  assert.equal(home.after.clicks, null);
  assert.equal(home.after.reportedDays, 0);
  assert.equal(home.tools.find(t => t.key === 'new-tool').seenBefore, false);
});

test('Missing dates block a comparison while unreported rows and true zeros stay distinct', () => {
  const r = fixture();
  r.days.splice(3, 1);
  r.days.at(-1).site = [0, 0, null];
  const source = readHistory(r);
  assert.equal(compareHistory(source, 1).reason, 'gap');
  assert.equal(compareHistory(source, 2, 'release').reason, 'gap');
  const series = trendHistory(source);
  assert.equal(series[3].date, '2026-12-27');
  assert.equal(series[3].missing, true);
  assert.equal(series[3].impressions, null);
  assert.equal(series[4].reported, true);
  assert.equal(series[4].impressions, 0);
  assert.equal(series[4].ctr, null);
  assert.equal(series[4].position, null);
  const tools = trendHistory(source, 'atlas');
  assert.equal(tools[4].missing, false);
  assert.equal(tools[4].reported, false);
  assert.equal(tools[4].impressions, null);
  assert.equal(tools[0].position, 3);
});

test('A pending or short report does not fabricate a baseline', () => {
  const r = fixture();
  r.days.length = 3;
  const data = readHistory(r);
  const c = compareHistory(data, 7, 'release');
  assert.ok(c.waiting);
  assert.equal(c.reason, 'pending');
  assert.equal(c.length, 0);
  assert.equal(c.after, null);
  assert.deepEqual(c.tools, []);
  assert.equal(compareHistory(data, 7).reason, 'short');
  assert.equal(compareHistory(readHistory(report()), 7).reason, 'short');
  assert.throws(() => compareHistory(data, 0));
  assert.throws(() => compareHistory(data, 7, 'unknown'));
});

test('Rolling dates follow Pacific labels through the fall clock change', () => {
  const data = readHistory(report(...['2026-10-30','2026-10-31','2026-11-01','2026-11-02'].map(d => day(d))));
  const c = compareHistory(data, 2);
  assert.equal(c.before.end, '2026-10-31');
  assert.equal(c.after.start, '2026-11-01');
  assert.equal(c.after.impressions, 20);
  assert.equal(trendHistory(data).length, 4);
});

test('Terms are opaque keys even if they resemble markup, formulas or object properties', () => {
  const terms = ['__proto__', 'constructor', '<img onerror=1>', '=1+2', 'Québec'];
  const r = fixture();
  r.days[4].queries = terms.map(term => [term, 0, 1, 3]);
  const c = compareHistory(readHistory(r), 1);
  assert.deepEqual(c.queries.filter(q => q.seenAfter).map(q => q.key), terms);
});

test('Reject malformed dates, metrics, duplicate rows and keys outside the archive contract', () => {
  for (const change of [
    r => r.version++, r => r.generated = 'not a date', r => r.days.reverse(),
    r => r.days[0].date = '2026-11-31', r => r.days[0].date = r.days[1].date,
    r => r.days[4].date = '2030-01-01', r => r.days[0].site = [1, 0, null],
    r => r.days[0].tools[0][3] = -1, r => r.days[0].tools[0][0] = 'https://example.com/',
    r => r.days[0].queries[0][1] = 0.5, r => r.days[0].queries[0][2] = '2',
    r => r.days[0].pairs[0][4] = Infinity, r => r.days[0].pairs[0].pop(),
    r => r.days[0].pairs.push(r.days[0].pairs[0]), r => r.days[0].queries[0][0] = '',
    r => r.days[0].limited = ['wrong'], r => delete r.days[1].queries,
  ]) {
    const data = fixture();
    change(data);
    assert.throws(() => readHistory(data), /did not validate/);
  }
});
