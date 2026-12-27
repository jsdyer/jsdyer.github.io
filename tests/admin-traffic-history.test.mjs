import test from 'node:test';
import assert from 'node:assert/strict';
import {historyRows,historyPair,historyCsv} from '../admin/traffic-history.mjs';

const query={tool:'robotwatch',window:'48h',days:30};
const packet={...query,from:'2026-11-30',through:'2026-12-29',rows:[]};
function capture(date,partial=false) {
  const day='2026-12-'+date;
  const end=partial?day+'T20:15:00.000Z':new Date(Date.parse(day)+86400000).toISOString();
  return {day,end,partial,opens:10,inputs:5,measured:9,estimate:7,actionOpens:4,actionSignals:1,
    actionIps:1,actionCovered:1,held:2,kept:8,keptIps:6,keptActionIps:1,peak:5,outsidePeak:3,
    activeMinutes:6,toolViews:55};
}

test('archive keeps one snapshot per UTC date, including gaps and partial days',()=>{
  assert.deepEqual(historyRows(packet,query),[]);
  const recent=capture(29,true), full=capture(25);
  assert.deepEqual(historyRows({...packet,rows:[full,recent]},query),[recent,full]);
  for (const rows of [[recent,recent],[{...recent,day:'2026-11-29'}],
      [{...full,end:full.day+'T00:00:00.000Z'}],[{...full,end:'2026-12-26T00:00:00.001Z'}],
      [{...full,partial:'false'}],[{...full,day:'2026-12-32'}],[null]]) {
    assert.equal(historyRows({...packet,rows},query),null);
  }
});

test('archive rejects mismatched scope, malformed counts, and conflicting totals',()=>{
  for (const change of [{tool:'namewaves'},{window:'7d'},{days:90},{from:'2026-11-29'},{through:'2026-11-29'}]) {
    assert.equal(historyRows({...packet,...change},query),null);
  }
  for (const tool of ['site','noticeguide','pwncheck-kanon','=1+1']) {
    assert.equal(historyRows({...packet,tool},{...query,tool}),null);
  }
  for (const change of [{opens:null},{inputs:-1},{estimate:'7'},{actionIps:1.3},{toolViews:5},
      {keptActionIps:Number.MAX_SAFE_INTEGER+1},{held:4}]) {
    assert.equal(historyRows({...packet,rows:[{...capture(25),...change}]},query),null);
  }
});

test('CSV uses only allowed aggregate fields and keeps unmeasured estimates blank',()=>{
  const row={...capture(25),actionSignals:0,actionIps:null,keptActionIps:0,ip:'192.0.2.1',note:'=1+1'};
  const rows=historyRows({...packet,rows:[row]},query);
  assert.equal(rows[0].actionIps,null);
  assert.equal(rows[0].keptActionIps,0);
  assert.equal(Object.hasOwn(rows[0],'ip'),false);
  const [header,data,empty]=historyCsv(rows,query).split('\r\n');
  assert.match(header,/Peak minute,Outside busiest 5 min,Active minutes/);
  assert.equal(data,'robotwatch,48h,2026-12-25,2026-12-26T00:00:00.000Z,false,10,5,7,0,,8,6,0,2,5,3,6,9,4,1,55');
  assert.equal(empty,'');
});

test('weekly archives use UTC day peaks and permit events for opens preceding the window',()=>{
  const week={...query,window:'7d',days:365};
  const row={...capture(26),activeMinutes:null,actionOpens:0,actionSignals:12};
  const rows=historyRows({...packet,...week,rows:[row]},week);
  assert.equal(rows[0].actionSignals,12);
  assert.match(historyCsv(rows,week),/Peak day,Outside busiest day/);
  assert.match(historyCsv(rows,week),/Active minutes,Peak minute,Busiest 5 min/);
});

test('defaults prefer separate, complete windows while allowing the first partial snapshot',()=>{
  const rows=[capture(29,true),capture(28),capture(27),capture(26),capture(21)];
  assert.deepEqual(historyPair(rows,'48h'),{first:rows[3],last:rows[1]});
  assert.deepEqual(historyPair(rows,'7d'),{first:rows[4],last:rows[1]});
  assert.deepEqual(historyPair(rows.slice(0,1),'7d'),{first:undefined,last:rows[0]});
  assert.deepEqual(historyPair(rows.slice(0,2),'7d'),{first:rows[1],last:rows[0]});
});
