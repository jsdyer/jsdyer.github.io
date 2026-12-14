import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const src = file => readFileSync(new URL('../tools/waystation/internal/viewer/static/'+file,import.meta.url),'utf8');
const review = runInNewContext(src('app.js').split('const label =')[0] + src('review.js') + '\ncaptureReview', {URL});
const host = 'https://archive.example/';
const page = (name, links) => ({url:host+name, links, media_type:'text/html', hash:'saved'});
test('shared file outranks a lone missing link and external links stay separate',()=>{
 const resources=Array.from({length:5},(_,i)=>page(i,[host+'style.css',host+'style.css','https://elsewhere.example/']));
 resources[0].links.push(host+'single');
 resources.push({url:host+'style.css',error:'HTTP 404'});
 const report=review({seeds:[host],resources});
 assert.deepEqual(Array.from(report.rows,r=>r.count),[5,1]);
 assert.equal(report.rows[0].example,resources[0]);
 assert.equal(report.rows[0].error,'HTTP 404');
 assert.equal(report.excluded,1);
});
test('redirect aliases, CSS cycles, missing CSS dependencies and capture boundaries',()=>{
 const resources=[page(1,[host+'style',host+'image',host+'2']),page(2,[host+'other']),
  {url:host+'assets',final_url:host+'style',media_type:'text/css',hash:'saved',links:[host+'style',host+'image']}];
 const report=review({seeds:[host],resources});
 assert.equal(report.rows.length,2);
 assert.ok(report.rows.every(r=>r.count===1));
 assert.equal(review({seeds:[host],resources},2).truncated,true);
 resources.push({url:host+'style',error:'missing'});
 assert.ok(review({seeds:[host],resources}).rows.some(r=>r.url===host+'style'));
});
