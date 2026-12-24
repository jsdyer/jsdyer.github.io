import test from 'node:test';
import assert from 'node:assert/strict';
import {URL_CATALOGUE, loader, search, validate} from './catalogue.mjs';

function tool(id, title, description, tags=[], category='records', access='browser') {
  const source='https://github.com/jsdyer/'+id;
  return {id,title,description,tags,category,access,source,
    url:access==='browser' ? 'https://coolcode.ca/'+id+'/' : source+'#readme'};
}

function fixture() {
  return {
    schema:'coolcode.catalogue.v1', count:5,
    categories:[{id:'records',title:'Records',count:3},{id:'places',title:'Places',count:2}],
    tools:[
      tool('atlas','Québec Atlas','Montréal locations',['ATIP'],'places'),
      tool('reports','Annual reports','ATIP counts',['financial']),
      tool('archive','Archived files','ATIP releases',[],'places','install'),
      tool('trends','ATIP trends','Compare releases'),
      tool('atip','Records Explorer','Federal releases',['accès à l’information'])
    ]
  };
}
const ids = result => result.tools.map(t=>t.id);

test('search ranks exact IDs and titles, then descriptions and tags, breaking ties by ID',()=>{
  const data=validate(fixture());
  const results=search(data,{query:'atip'});
  assert.deepEqual(ids(results),['atip','trends','archive','reports','atlas']);
  assert.ok(results.tools.every(t=>!('tags' in t)));
  assert.deepEqual(data.tools[0].tags,['ATIP']);
  assert.deepEqual(ids(search(data,{query:'Québec Atlas'})),['atlas']);
  assert.deepEqual(ids(search(data,{query:'ATIP releases'})),['trends','atip','archive']);
});

test('search normalizes accents, case and punctuation, requires every word and combines filters',()=>{
  const data=validate(fixture());
  assert.deepEqual(ids(search(data,{query:'  MoNTREAL-Québec / atip  '})),['atlas']);
  assert.deepEqual(ids(search(data,{query:'acces a L\'INFORMATION'})),['atip']);
  assert.deepEqual(ids(search(data,{query:'ATIP',category:'places',access:'browser'})),['atlas']);
  assert.deepEqual(ids(search(data,{query:'ATIP',access:'install'})),['archive']);
  assert.deepEqual(ids(search(data,{query:'ATIP',category:'records',access:'install'})),[]);
  assert.deepEqual(search(data,{query:'ATIP bananas'}),{total:0,offset:0,nextOffset:null,tools:[]});
});

test('pagination keeps total matches and stops at the last page or beyond it',()=>{
  const data=validate(fixture());
  const page=offset=>search(data,{query:'ATIP',limit:2,offset});
  const first=page(0), middle=page(first.nextOffset), last=page(middle.nextOffset);
  assert.deepEqual([first,middle,last].map(p=>[p.total,p.offset,p.nextOffset]),[[5,0,2],[5,2,4],[5,4,null]]);
  assert.deepEqual([first,middle,last].flatMap(ids),ids(search(data,{query:'ATIP'})));
  assert.deepEqual(page(8),{total:5,offset:8,nextOffset:null,tools:[]});
  assert.equal(search(data,{query:'ATIP',limit:5}).nextOffset,null);
});

test('validation rejects inconsistent counts, duplicate IDs, unknown groups and unsafe or oversized fields',()=>{
  for (const change of [
    d=>d.schema='coolcode.catalogue.v2', d=>d.count++, d=>d.categories[0].count++,
    d=>d.categories.push(d.categories[0]), d=>d.tools[0]=d.tools[1],
    d=>d.tools[0].category='missing', d=>d.tools[0].id='../atlas',
    d=>d.tools[0].access='unknown', d=>d.tools[0].title='Two\nlines',
    d=>d.tools[0].description='x'.repeat(1001), d=>d.tools[0].tags=Array(1501).fill('tag'),
    d=>d.tools[0].url='https://coolcode.ca/other/', d=>d.tools[0].url+='?q=private',
    d=>d.tools[2].url='https://example.org/file', d=>d.tools[0].source='https://github.com/jsdyer/../other',
    d=>d.tools[0].source='https://github.com.example.org/jsdyer/atlas'
  ]) {
    const bad=fixture();
    change(bad);
    assert.throws(()=>validate(bad),String(change));
  }
  const extra=fixture();
  extra.tools[0].unexpected='ignore';
  extra.unexpected='ignore';
  assert.deepEqual(validate(extra),fixture());
});

test('concurrent callers share one fixed anonymous GET, local searches make no requests and cache expires',async()=>{
  let time=0;
  const calls=[];
  const read=loader(async (...args)=>{
    calls.push(args);
    return Response.json(fixture());
  },()=>time);
  const [a,b]=await Promise.all([read(),read()]);
  assert.equal(a,b);
  search(a,{query:'unpublished query',category:'records',access:'browser'});
  time=15*60*1000-1;
  search(await read(),{query:'a different phrase'});
  assert.equal(calls.length,1);
  time++;
  assert.notEqual(await read(),a);
  assert.equal(calls.length,2);
  assert.equal(URL_CATALOGUE,'https://coolcode.ca/api/v1/tools.json');
  for (const [url,options] of calls) {
    assert.equal(url,URL_CATALOGUE);
    const {signal,...other}=options;
    assert.ok(signal instanceof AbortSignal);
    assert.deepEqual(other,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',
      headers:{Accept:'application/json'}});
  }
});

test('a failed refresh rejects expired data, clears the in-flight request and retries',async()=>{
  let time=0, attempts=0;
  const read=loader(async()=>{
    if (++attempts===2) throw Error('offline');
    return Response.json(fixture());
  },()=>time);
  await read();
  time=15*60*1000;
  await assert.rejects(read(),/offline/);
  assert.deepEqual(await read(),fixture());
  assert.equal(attempts,3);
});

const jsonHeaders={'Content-Type':'application/json; charset=UTF-8'};
function stream(chunks) {
  return new Response(new ReadableStream({start(controller) {
    for (const chunk of chunks) controller.enqueue(chunk);
    controller.close();
  }}),{headers:jsonHeaders});
}

test('loader decodes multibyte characters split across chunks and rejects malformed or oversized responses',async()=>{
  const bytes=new TextEncoder().encode(JSON.stringify(fixture()));
  const split=bytes.indexOf(0xc3)+1;
  assert.ok(split>0);
  assert.deepEqual(await loader(async()=>stream([bytes.slice(0,split),bytes.slice(split)]))(),fixture());
  for (const fail of [
    ()=>Response.json(fixture(),{status:503}),
    ()=>new Response(JSON.stringify(fixture()),{headers:{'Content-Type':'text/html'}}),
    ()=>new Response(null,{headers:jsonHeaders}),
    ()=>new Response('{',{headers:jsonHeaders}),
    ()=>stream([Uint8Array.of(0xc3)]),
    ()=>Response.json({...fixture(),count:123}),
    ()=>Response.json(fixture(),{headers:{'Content-Length':String(4*1024*1024+1)}})
  ]) await assert.rejects(loader(fail)());
  const whitespace=new Uint8Array(4*1024*1024).fill(32);
  await assert.rejects(loader(()=>stream([whitespace,bytes]))(),/too large/i);
});
