import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gzipSync} from 'node:zlib';

test('the complete production include stays within the discovery delivery budget',()=>{
  const source=readFileSync(new URL('../dist/assets/tool-metrics.js',import.meta.url),'utf8');
  assert.ok(source.includes('coolcodeSuggestionEvent'));
  assert.ok(source.includes('tool-finder-index.js'));
  assert.ok(gzipSync(source,{level:9}).byteLength<72*1024);
});
