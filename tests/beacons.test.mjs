import assert from 'node:assert/strict';
import {test} from 'node:test';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import worker from '../services/beacons/worker.mjs';

const schema = readFileSync(new URL('../services/beacons/schema.sql',import.meta.url),'utf8');
const sample = {name:'Lumière du Large',keeper:'Marie',scene:'atlantic',sky:'night',tower:'bands',
  paint:'red',lamp:'warm',extra:'whale',times:[5,10,5,25]};
const origin = 'https://coolcode.ca';
function fixture(t) {
  const sql = new DatabaseSync(':memory:');
  t.after(() => sql.close());
  sql.exec('PRAGMA foreign_keys=ON');
  sql.exec(schema);
  sql.exec(schema);
  const DB = {
    prepare(query) {
      const statement = sql.prepare(query);
      return {bind(...args) {
        return {
          first:() => statement.get(...args),
          run:() => ({results:statement.all(...args)})
        };
      }};
    },
    batch:statements => statements.map(s => s.run())
  };
  async function call(method,path='',opts={}) {
    const headers = {'Content-Type':'application/json','CF-Connecting-IP':opts.ip || '192.0.2.12'};
    if (opts.origin !== null) headers.Origin = opts.origin ?? origin;
    if (opts.key) headers.Authorization = 'Bearer ' + opts.key;
    const body = opts.raw ?? (opts.design ? JSON.stringify({design:opts.design}) : undefined);
    const request = new Request('https://example.org/lights'+path,{method,headers:{...headers,...opts.headers},body});
    const response = await worker.fetch(request,{DB});
    const data = response.status === 204 ? null : await response.json();
    if (response.status >= 400) assert.equal(typeof data.error,'string');
    assert.equal(response.headers.get('cache-control'),'no-store');
    assert.equal(response.headers.get('access-control-allow-origin'),origin);
    return {status:response.status,headers:response.headers,data};
  }
  return {DB,sql,call};
}

test('create, view, verify ownership, change and remove a light with separate public and private values',async t => {
  const {call,sql} = fixture(t);
  const saved = await call('POST','',{design:sample});
  assert.equal(saved.status,201);
  const {id,key} = saved.data;
  assert.match(id,/^[a-f0-9]{32}$/);
  assert.match(key,/^[a-f0-9]{64}$/);
  const path = '/' + id;
  assert.notEqual(sql.prepare('SELECT edit_hash FROM lights').get().edit_hash,key);
  const second = (await call('POST','',{design:sample})).data;
  assert.notEqual(second.id,id);
  assert.notEqual(second.key,key);
  assert.deepEqual((await call('GET',path,{origin:null})).data,{design:sample});
  assert.deepEqual((await call('GET',path,{key})).data,{design:sample});
  assert.equal((await call('GET',path,{key:second.key})).status,403);
  assert.equal((await call('GET',path,{headers:{Authorization:'invalid'}})).status,403);
  assert.equal((await call('DELETE',path,{key:second.key})).status,403);
  assert.equal((await call('PUT',path,{design:sample,key:second.key})).status,403);
  assert.equal((await call('DELETE',path)).status,403);
  const edited = {...sample,name:'  Another light  ',keeper:undefined,times:[100,5]};
  assert.deepEqual((await call('PUT',path,{design:edited,key})).data,{id});
  assert.deepEqual((await call('GET',path)).data,{design:{...edited,name:'Another light',keeper:''}});
  assert.deepEqual((await call('DELETE',path,{key})).data,{deleted:true});
  assert.equal((await call('GET',path)).status,404);
  assert.deepEqual((await call('GET','/'+second.id)).data,{design:sample});
});

test('new tower styles round-trip independently and older designs retain their original fields',async t => {
  const {call,sql} = fixture(t);
  const design = {...sample,shape:'square',house:'attached',paint:'black'};
  const created = await call('POST','',{design});
  assert.equal(created.status,201);
  const {id,key} = created.data;
  const path = '/' + id;
  assert.deepEqual((await call('GET',path)).data,{design});
  for (const updated of [
    {...sample,shape:'round',tower:'plain'},
    {...sample,shape:'octagonal',house:'none'},
    {...sample,shape:'classic',house:'cottage'},
    {...sample,house:'attached'},
    sample
  ]) {
    assert.equal((await call('PUT',path,{key,design:updated})).status,200);
    const before = sql.prepare('SELECT design FROM lights WHERE id=?').get(id).design;
    assert.deepEqual(JSON.parse(before),updated);
    assert.deepEqual((await call('GET',path,{key})).data,{design:updated});
    assert.equal(sql.prepare('SELECT design FROM lights WHERE id=?').get(id).design,before);
  }
});

test('no public list, no arbitrary fields or URLs and origin checks on writes',async t => {
  const {call} = fixture(t);
  assert.equal((await call('GET')).status,405);
  assert.equal((await call('GET','/short')).status,404);
  assert.equal((await call('POST','?x=test',{design:sample})).status,404);
  assert.equal((await call('OPTIONS')).status,204);
  assert.equal((await call('OPTIONS','',{origin:'https://example.org'})).status,403);
  assert.equal((await call('POST','',{origin:null,design:sample})).status,403);
  assert.equal((await call('POST','',{origin:'https://example.org',design:sample})).status,403);
  assert.equal((await call('POST','',{raw:'{'})).status,400);
  assert.equal((await call('POST','',{raw:'x'.repeat(4097)})).status,413);
  assert.equal((await call('POST','',{design:sample,headers:{'Content-Type':'text/plain'}})).status,415);
  assert.equal((await call('POST','',{raw:JSON.stringify({design:sample,email:'private'})})).status,400);
  for (const change of [
    {shape:'hexagon'},{shape:null},{house:'castle'},{house:false},{tower:'round'},{paint:'pink'},
    {name:' '},{name:'x'.repeat(49)},{name:'<tag>'},{keeper:'x'.repeat(33)},{keeper:null},
    {name:'a\nb'},{lamp:'pink'},{scene:'unknown'},{extra:'https://example.org/'},{upload:1},
    {times:[1,10]},{times:[5,101]},{times:[5.5,10]},{times:[5,10,10]},{times:[]},
    {times:Array(14).fill(10)},{times:['10',10]}
  ]) assert.equal((await call('POST','',{design:{...sample,...change}})).status,400,JSON.stringify(change));
  const boundary = {...sample,name:'a'.repeat(48),keeper:'b'.repeat(32),times:Array(12).fill(5)};
  assert.equal((await call('POST','',{design:boundary})).status,201);
});

test('limited creation, separate edit allowance, rotating salted counters and expiry',async t => {
  const {call,sql,DB} = fixture(t);
  t.mock.method(Date,'now',()=>1200000);
  const first = (await call('POST','',{design:sample})).data;
  for (let i=1;i<8;i++) assert.equal((await call('POST','',{design:sample})).status,201);
  const limited = await call('POST','',{design:sample});
  assert.equal(limited.status,429);
  assert.equal(limited.headers.get('retry-after'),'600');
  assert.equal((await call('POST','',{design:sample,ip:'192.0.2.13'})).status,201);
  assert.equal((await call('DELETE','/'+first.id,{key:first.key})).status,200);
  const hashes = sql.prepare('SELECT client FROM writes').all().map(r=>r.client);
  assert.equal(hashes.length,3);
  assert.ok(hashes.every(h=>/^[a-f0-9]{64}$/.test(h)));
  Date.now.mock.mockImplementation(()=>1800000);
  assert.equal((await call('POST','',{design:sample})).status,201);
  assert.ok(!hashes.includes(sql.prepare('SELECT client FROM writes').get().client));
  Date.now.mock.mockImplementation(()=>2400000);
  await worker.scheduled(null,{DB});
  assert.equal(sql.prepare('SELECT count(*) n FROM windows').get().n,0);
  assert.equal(sql.prepare('SELECT count(*) n FROM writes').get().n,0);
  assert.equal(sql.prepare('SELECT count(*) n FROM lights').get().n,9);
});

test('full registry blocks creation but an owner can edit or delete and free space',async t => {
  const {call,sql} = fixture(t);
  const {id,key} = (await call('POST','',{design:sample})).data;
  sql.exec("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<4999) " +
    "INSERT INTO lights SELECT printf('%032x',i),'{}',printf('%064x',i),0,0 FROM n");
  assert.equal((await call('POST','',{design:sample})).status,503);
  assert.equal((await call('PUT','/'+id,{key,design:sample})).status,200);
  assert.equal((await call('DELETE','/'+id,{key})).status,200);
  assert.equal((await call('POST','',{design:sample})).status,201);
});
