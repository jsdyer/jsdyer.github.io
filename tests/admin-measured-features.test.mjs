import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {measuredFeatures} from '../admin/tool-link.mjs';
import {readSearchReport} from '../admin/search-report.mjs';

const data = file => JSON.parse(readFileSync(new URL('../data/' + file + '.json', import.meta.url), 'utf8'));
const genres = new Map(data('categories').map(c => [c.id, c.title]));
const catalog = data('tools').map(t => ({...t, genre: genres.get(t.category)}));
const merged = data('unlisted-tools').filter(t => t.parent);

test('each moved tool retains one direct traffic link without listing the directory', () => {
  const features = measuredFeatures(catalog, merged);
  const measured = [...catalog, ...features];
  assert.equal(features.length, merged.length);
  assert.equal(new Set(measured.map(t => t.id)).size, measured.length);
  assert.ok(!measured.some(t => t.id === 'directory'));
  assert.ok(!catalog.some(t => t.id === 'doctorcompass'));
  for (const {id, parent} of merged) {
    const entry = features.find(t => t.id === id);
    assert.equal(entry.access, 'browser');
    assert.equal(entry.url, '/' + parent + '/' + id + '/');
    assert.equal(entry.genre, parent === 'directory' ? genres.get('places') : catalog.find(t => t.id === parent).genre);
  }
});

test('Search Console joins both URLs and leaves unrelated directory pages unmatched', () => {
  const measured = [...catalog, ...measuredFeatures(catalog, merged)];
  const csv = ['Pages,Clicks,Impressions', ...merged.flatMap(({id, parent}) => [
    'https://coolcode.ca/' + id + '/,1,10',
    'https://coolcode.ca/' + parent + '/' + id + '/index.html,2,20',
  ]), 'https://coolcode.ca/directory/,7,70', 'https://coolcode.ca/directory/unreleased/,9,90'].join('\n');
  const report = readSearchReport(csv, measured);
  assert.equal(report.unmatched, 2);
  assert.equal(report.tools.length, merged.length);
  for (const {id} of merged) {
    const row = report.tools.find(t => t.id === id);
    assert.equal(row.clicks, 3);
    assert.equal(row.impressions, 30);
  }
});

test('the directory exception cannot admit arbitrary children, prototypes or overlapping IDs', () => {
  const listed = [{id:'public', access:'browser'}, {id:'install', access:'install'}];
  assert.deepEqual(measuredFeatures(listed, [
    {id:'other', parent:'directory'}, {id:'doctorcompass', parent:'another'},
    {id:'public', parent:'public'}, {id:'private'}, {id:'extra', parent:'install'},
  ]), []);
  assert.deepEqual(measuredFeatures([...listed, {id:'doctorcompass', access:'browser'}],
    [{id:'doctorcompass', parent:'directory'}]), []);
});
