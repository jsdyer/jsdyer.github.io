import test from 'node:test';
import assert from 'node:assert/strict';
import {captures,describe,filtered,fortnight,identity,patterns,toolLabel} from '../admin/pattern-monitor.mjs';

const day='2026-12-26', range=fortnight(day), through=Date.parse(day)+4*60_000;
const hit={kind:'continuous',family:'Swift',other:null,tool:null,volume:999,metric:1000,
  active:true,firstSeen:through,lastSeen:through};
const pause={...hit,kind:'pauses',volume:45,metric:49};
const pair={...hit,kind:'render',family:'Finch',other:'Finch-render',volume:180,metric:70};
const earlier={...hit,active:false,firstSeen:through-60_000,lastSeen:through-60_000};
const packet=signals=>({version:1,...range,cases:[],days:[{day,through,closed:false,signals}]});

test('all 15 checks have distinct reviewed replays',()=>{
  assert.equal(Object.keys(patterns).length,15);
  assert.equal(new Set(Object.values(patterns).map(p=>p.caseId)).size,15);
  for(const s of [hit,pause,pair])assert.equal(patterns[s.kind].chart,'rhythm');
});
test('owner views retain both provisional and expired matches without waiting for release',()=>{
  const rows=captures(packet([earlier,pause,pair]),range);
  assert.equal(rows[0].missing,true);
  assert.deepEqual(filtered(rows,'','Swift')[1].signals,[pause,earlier]);
  assert.deepEqual(filtered(rows,'render','Finch-render')[1].signals,[pair]);
  assert.deepEqual(filtered(rows,'pauses','Finch-render')[1].signals,[]);
  assert.equal(identity(day,hit),identity(day,earlier));
  assert.notEqual(identity(day,hit),identity(day,pause));
  assert.throws(()=>captures(packet([{...earlier,active:true}]),range));
  assert.throws(()=>captures(packet([{...hit,kind:'unknown'}]),range));
});
test('activity minutes, silent minutes and file shares retain separate units',()=>{
  assert.match(describe(hit),/999 of 1,000 minutes.*1 minute with no observed requests/);
  assert.match(describe(pause),/45 and 49 minutes/);
  assert.match(describe(pair),/180 requests.*70 to under 80 percentage points/);
});

test('later rules exclude pre-launch dates and keep sitewide evidence in the right units',()=>{
  const start='2026-12-27', range=fortnight(start)
  const through=Date.parse(start)+3600000
  const report=signals=>({version:1,...range,cases:[],days:[...packet([]).days,
    {day:start,through,closed:false,signals}]})
  const sample=(kind,volume,metric)=>({...hit,kind,volume,metric,firstSeen:through,lastSeen:through})
  const studies=[sample('backoff',20,900),sample('batches',120,3),sample('cutoff',40,2),sample('redirect',50,80)]
  const rows=captures(report(studies),range)
  const messages=[/15 min 0 s/,/3 similar bursts.*120 requests/,/2 passes included.*final second.*40 child/,/80% to under 90% of 50/]
  studies.forEach((s,i)=>{
    assert.equal(patterns[s.kind].chart,'study')
    assert.match(describe(s),messages[i])
    const shown=filtered(rows,s.kind,'')
    assert.equal(shown.filter(r=>r.beforeStart).length,2)
    assert.equal(shown.filter(r=>!r.missing).length,1)
    assert.deepEqual(shown.at(-1).signals,[s])
    for(const patch of [{volume:s.volume-1},{other:'Swift'},{tool:'flightweather'},{metric:s.metric-1}])
      assert.throws(()=>captures(report([{...s,...patch}]),range))
  })
  assert.equal(filtered(rows,'','').filter(r=>!r.missing).length,2)
  assert.match(describe(sample('redirect',60,100)),/^100% of 60/)
  assert.throws(()=>captures(report([sample('redirect',60,99)]),range))
  assert.throws(()=>captures(report([sample('backoff',20,21601)]),range))
})


test('directory, concentration, timing and browser checks start after older captures and keep their units',()=>{
  const start='2026-12-28', range=fortnight(start), through=Date.parse(start)+3600000
  const sample=(kind,volume,metric,tool=null,family='Example')=>({...hit,kind,volume,metric,tool,family,firstSeen:through,lastSeen:through})
  const check=(signals,day=start)=>captures({version:1,...range,cases:[],days:[{day,through:Date.parse(day)+3600000,signals}]},range)
  const outside=sample('outside',1440,50,'flightweather')
  const focus=sample('focus',1000,80,'ix-ledger')
  const clock=sample('clock',3,5)
  const self=sample('self',10000,40,null,'CoolCode checks')
  const valid=[outside,focus,clock,self]
  const rows=check(valid)
  const messages=[/1,440 of 2,880 unlisted/,/1,000 HTTP requests.*80% to under 90%/,/3 sitemap passes.*5 minutes apart/,/10,000 browser task requests.*40% to under 50%/]
  valid.forEach((s,i)=>{
    assert.equal(patterns[s.kind].chart,'watch')
    assert.match(describe(s),messages[i])
    const shown=filtered(rows,s.kind,s.family)
    assert.equal(shown.filter(d=>d.beforeStart).length,3)
    assert.deepEqual(shown.at(-1).signals,[s])
    assert.throws(()=>check([{...s,firstSeen:through-86400000,lastSeen:through-86400000}],'2026-12-27'))
    for(const patch of [{volume:s.volume-1},{other:'Swift'},{metric:s.metric-1},{metric:s.metric+.5}])
      assert.throws(()=>check([{...s,...patch}]))
  })
  assert.equal(toolLabel(focus),'IX Ledger')
  assert.equal(toolLabel({...focus,tool:'new-slug'}),'new-slug')
  assert.equal(toolLabel({...focus,tool:'constructor'}),'constructor')
  check([{...outside,volume:100,metric:0},{...focus,tool:'future-tool',metric:100},{...self,metric:100},{...clock,metric:720}])
  for(const invalid of [{...outside,tool:'importtrail'},{...outside,volume:2881,metric:100},{...focus,tool:'../bad'},
    {...focus,tool:'Upper'},{...focus,tool:'a'.repeat(81)},{...focus,metric:99},{...clock,tool:'flightweather'},
    {...clock,metric:721},{...self,family:'Swift'},{...self,tool:'flightweather'},{...self,metric:111}])
    assert.throws(()=>check([invalid]))
})
