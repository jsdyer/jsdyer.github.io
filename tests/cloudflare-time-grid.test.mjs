import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {advance,release,DAY,iso} from '../services/cloudflare-edge/history.mjs';
import {pack} from '../services/cloudflare-edge/collector.mjs';
import {releaseTimeGrid,checkedTimeGrid,backfillTimeGrid} from '../services/cloudflare-edge/time-grid.mjs';

const raw=(count,userAgent,at)=>({count,dimensions:{
  clientRequestPath:'/private/path',userAgent,edgeResponseStatus:200,
  datetimeMinute:iso(at),clientRequestHTTPMethodName:'GET',cacheStatus:'hit',clientCountryName:'CA'
},sum:{edgeResponseBytes:count*123},avg:{sampleInterval:2}});
const H=3600000;
function report(day='2027-01-02',extras=()=>[]){
  let r;
  for(let i=0;i<24;i++){
    const t=Date.parse(day)+H*i;
    const rows=i===9?[]:[raw(25+i,'private',t),raw(50+i,'GPTBot/1.0',t),raw(15,'CoolCodeCheck/1.0',t)];
    rows.push(...extras(i,t));
    r=advance(r,t,t+H,rows);
  }
  return r;
}
const sum=a=>a.reduce((s,n)=>s+(n??0),0);

test('all requests and transferred bytes reconcile with the daily record, including a measured zero',()=>{
  const r=report(),grid=releaseTimeGrid(r);
  assert.equal(grid.bytes,r.bytes);
  assert.equal(grid.namedBytes,r.crawlers*123);
  assert.equal(grid.checkBytes,23*15*123);
  assert.equal(grid.total,r.requests);
  assert.equal(grid.namedTotal,r.crawlers);
  assert.equal(grid.checkTotal,23*15);
  assert.equal(grid.sampled,true);
  assert.equal(grid.requests[9],0);
  assert.equal(grid.named[9],0);
  assert.equal(grid.requests[23],136);
  assert.equal(grid.named[23],88);
  assert.equal(sum(grid.requests),grid.total);
  assert.equal(sum(grid.named),grid.namedTotal);
  assert.deepEqual(checkedTimeGrid({...grid,password:'secret',host:'secret'},release(r)),grid);
  assert.doesNotMatch(JSON.stringify(grid),/private|GPTBot|CoolCode|secret/);
});

test('a missing, partial, malformed or mismatched hour never becomes a quiet hour',()=>{
  const r=report();
  for(const changes of [{partial:true},{limited:true},{from:iso(Date.parse(r.day)+60000)},
    {until:iso(Date.parse(r.day)+DAY-60000)},{hours:r.hours.slice(1)},{hours:null},
    {hours:[r.hours[1],...r.hours.slice(1)]},{bytes:r.bytes+1},{crawlers:r.crawlers-1},
    {requests:r.requests-8},{bots:r.bots.slice(1)},{sampled:1}]){
    assert.equal(releaseTimeGrid({...r,...changes}),undefined);
  }
  assert.deepEqual(releaseTimeGrid({...r,hours:[...r.hours].reverse()}),releaseTimeGrid(r));
  for(const field of ['bytes','requests','crawlers']){
    const broken=structuredClone(r);
    delete broken.hours[0][field];
    assert.equal(releaseTimeGrid(broken),undefined);
  }
});

test('a small hidden family cannot be recovered from the daily or hourly partitions',()=>{
  const r=report('2026-12-30',(i,t)=>i===5?[raw(4,'Googlebot/2.1',t)]:[]);
  const p=release(r),grid=releaseTimeGrid(r);
  const known=p.bots.reduce((n,r)=>n+r.requests,0);
  assert.equal(known,r.crawlers-4);
  assert.equal(grid.namedTotal,null);
  assert.equal(grid.namedBytes,null);
  assert.equal(grid.checkTotal,345);
  assert.equal(grid.checks,null);
  assert.ok(grid.named.includes(null));
  assert.ok(sum(grid.named)+10<=known);
  assert.equal(sum(grid.requests),r.requests);
  const unpacked=r.hours.map(h=>h.crawlers??0);
  assert.throws(()=>checkedTimeGrid({...grid,named:unpacked},p));
  assert.throws(()=>checkedTimeGrid({...grid,namedTotal:r.crawlers,namedBytes:r.crawlers*123},p));
  assert.throws(()=>checkedTimeGrid({...grid,namedBytes:r.crawlers*123},p));
});

test('suppression protects small counts and their complements at each level',()=>{
  for(const input of [[1,'GPTBot/1.0'],[8,'ordinary']]){
    const r=report('2027-01-02',(i,t)=>i===9?[raw(...input,t)]:[]);
    const grid=releaseTimeGrid(r);
    assert.equal(grid.requests[9],null);
    assert.equal(grid.named[9],null);
    assert.ok(grid.total-sum(grid.requests)>=10);
    assert.ok(grid.namedTotal-sum(grid.named)>=10||!input[1].includes('GPTBot'));
  }
  const mixed=report('2027-01-02',(i,t)=>i===9?[raw(3,'ordinary',t),raw(28,'GPTBot/1.0',t)]:[]);
  const grid=releaseTimeGrid(mixed);
  assert.equal(grid.requests[9],31);
  assert.equal(grid.named[9],null);
  assert.throws(()=>checkedTimeGrid({...grid,named:grid.named.map((n,i)=>i===9?28:n)},release(mixed)));
});

test('checks require an independent hourly series that agrees with the daily check group',()=>{
  const r=report();
  const hours=r.hours.map(h=>({...h,checks:h.requests?15:0}));
  const grid=releaseTimeGrid({...r,hours});
  assert.equal(grid.checks[9],0);
  assert.equal(grid.checks[0],15);
  assert.equal(sum(grid.checks),grid.checkTotal);
  assert.equal(releaseTimeGrid({...r,hours:[{...hours[0],checks:17},...hours.slice(1)]}).checks,null);
  assert.equal(releaseTimeGrid(report('2027-01-01')).checks,null);
  const invalid={...grid,checks:grid.checks.map((n,i)=>i===7?8:n)};
  assert.throws(()=>checkedTimeGrid(invalid,release(r)));
  assert.throws(()=>checkedTimeGrid({...grid,checkTotal:360},release(r)));
  assert.throws(()=>checkedTimeGrid({...grid,sampled:false},release(r)));
  assert.throws(()=>checkedTimeGrid({...grid,named:[]},release(r)));
});

const schema=await readFile(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
test('closed-day recovery is idempotent, preserves companions and refuses stale updates',async()=>{
  const r=report('2026-12-26'),db=new DatabaseSync(':memory:');
  db.exec(schema);
  const saved={day:r.day,probes:{version:1},best:[]};
  const adapter={prepare(sql){return {bind(...params){
    const stmt=db.prepare(sql);
    return {first:()=>stmt.get(...params),run:()=>stmt.run(...params)};
  }}}};
  db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed,published) VALUES (?,?,0,?,?)')
    .run(r.day,Date.parse(r.until),await pack(r),JSON.stringify(release(r)));
  assert.equal(await backfillTimeGrid(adapter,r.day),'unavailable');
  db.prepare('INSERT INTO edge_trails(day,runs,replay) VALUES (?,?,?)').run(r.day,JSON.stringify(saved),'unchanged');
  const stale=backfillTimeGrid(adapter,r.day);
  db.prepare("UPDATE edge_trails SET runs=json_set(runs,'$.changed',1)").run();
  assert.equal(await stale,'retry');
  assert.equal(await backfillTimeGrid(adapter,r.day),'saved');
  assert.equal(await backfillTimeGrid(adapter,r.day),'existing');
  const record=db.prepare('SELECT runs,replay FROM edge_trails').get();
  assert.equal(record.replay,'unchanged');
  assert.deepEqual(JSON.parse(record.runs),{...saved,changed:1,timeGrid:releaseTimeGrid(r)});
  db.close();
});
