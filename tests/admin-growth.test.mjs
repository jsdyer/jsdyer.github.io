import test from 'node:test';
import assert from 'node:assert/strict';
import {growthDays, shortBursts, recentGrowth, searchDays, matchingGoogle, searchEngagement} from '../admin/growth-model.mjs';

const dates=['07','08','09','10','11','12'].map(d=>'2026-03-'+d);
const period={from:dates[0],through:dates.at(-1),days:dates.length};
const rows=dates.map((day,i)=>({
  day, current:i===5, partial:false, actionPartial:false, rule:'revised',
  opens:i*2, kept:i, held:i, actionIps:i, actionTools:i
}));
const data={...period,rows};

test('growth compares equal complete periods, averaging daily reach and omitting today',()=>{
  const daily=growthDays(data,period);
  const {size,earlier,later}=recentGrowth(daily,'kept');
  assert.equal(size,2);
  assert.deepEqual(earlier,{start:dates[1],end:dates[2],value:3});
  assert.deepEqual(later,{start:dates[3],end:dates[4],value:7});
  for(const key of ['actionIps','actionTools']){
    assert.equal(recentGrowth(daily,key).earlier.value,1.5);
    assert.equal(recentGrowth(daily,key).later.value,3.5);
  }
});

test('partial action coverage preserves measured values but stops automatic comparisons',()=>{
  const daily=growthDays(data,period);
  daily[4].actionPartial=true;
  assert.equal(daily[4].actionIps,4);
  assert.equal(recentGrowth(daily,'actionIps'),null);
  assert.equal(recentGrowth(daily,'kept').size,2);
  daily[3].rule='original';
  assert.equal(recentGrowth(daily,'kept'),null);
});

test('missing daily counts stay distinct from recorded zeros',()=>{
  const daily=growthDays({...data,rows:rows.filter((_,i)=>i!==3)},period);
  assert.equal(daily[0].kept,0);
  assert.equal(daily[3].kept,null);
  assert.equal(daily[3].actionIps,null);
  assert.equal(recentGrowth(daily,'kept'),null);
});

const referrals={...period,legacy:[{day:dates[1],duckduckgo:3,google:20}],
  rows:rows.map(({day,current},i)=>({
    day,current,partial:i===0,google:{total:12,opens:9,actions:2},
    googleOther:{total:4,opens:2,actions:1},duckduckgo:{total:3,opens:3,actions:0}
  }))};
const history={days:[0,1,3].map(i=>({date:dates[i],site:[i===1?0:1,43,6.3]}))};
test('Google compares only matching complete Pacific dates, even across the DST change',()=>{
  const {rows,legacy}=searchDays(referrals,period,history);
  assert.deepEqual(matchingGoogle(rows),{days:2,first:dates[1],last:dates[3],total:24,opens:18,actions:4,clicks:1});
  assert.equal(legacy[0].google,20);
  assert.equal(legacy[0].bing,null);
  assert.equal(rows[1].clicks,0);
  assert.equal(rows[2].clicks,null);
  assert.equal(rows[2].pending,false);
  assert.equal(rows[4].pending,true);
  assert.equal(rows[4].duckduckgo.actions,0);
  assert.equal(rows[4].googleOther.opens,2);
});

test('neither legacy UTC domains nor a missing search export supply a Pacific count',()=>{
  const {rows}=searchDays({...referrals,rows:[]},period,history);
  assert.equal(rows[1].google,null);
  assert.equal(matchingGoogle(rows),null);
  const unavailable=searchDays(referrals,period,null).rows;
  assert.equal(unavailable[0].google.opens,9);
  assert.equal(unavailable[0].clicks,null);
  assert.equal(matchingGoogle(unavailable),null);
});

test('referral rates use pooled opens on shared, complete Pacific dates, independent of Google exports',()=>{
  const {rows}=searchDays(referrals,period,null);
  assert.equal(searchEngagement(rows),null);
  for(const i of [0,1,3,5])rows[i].bing={total:2,opens:1,actions:1};
  rows[3].bing={total:21,opens:9,actions:0};
  assert.deepEqual(searchEngagement(rows),{
    days:2,start:dates[1],end:dates[3],provisional:false,sources:[
      {key:'google',total:24,opens:18,actions:4,rate:4/18},
      {key:'duckduckgo',total:6,opens:6,actions:0,rate:0},
      {key:'bing',total:23,opens:10,actions:1,rate:.1}
    ]
  });
});

test('partial counts, zero opens and unavailable actions never produce a misleading rate',()=>{
  const {rows}=searchDays(referrals,period,history);
  rows[0].bing={total:4,opens:3,actions:2};
  rows[5].bing={total:2,opens:1,actions:0};
  const preview=searchEngagement(rows);
  assert.equal(preview.provisional,true);
  assert.equal(preview.sources[2].opens,4);
  assert.ok(preview.sources.every(s=>s.rate===null));
  rows[2].bing={total:1,opens:0,actions:0};
  rows[2].google.actions=null;
  const comparison=searchEngagement(rows);
  assert.equal(comparison.provisional,false);
  assert.equal(comparison.sources[0].actions,null);
  assert.deepEqual(comparison.sources.map(s=>s.rate),[null,0,null]);
});

test('reject ambiguous dates and impossible values',()=>{
  assert.throws(()=>growthDays({...data,rows:[...rows,rows[1]]},period));
  assert.throws(()=>growthDays({...data,rows:[{...rows[0],held:-1}]},period));
  assert.throws(()=>growthDays({...data,rows:[{...rows[0],kept:1}]},period));
  assert.throws(()=>searchDays({...data,rows:[{...rows[0],bing:{opens:2,total:1}}]},period));
});

import {comparisonDates,growthTools,rankedGrowth} from '../admin/growth-tools.mjs';

const catalog=[
  {id:'almanac',title:'Almanac'},{id:'sales',title:'Sales · Almanac',parent:'almanac'},
  {id:'timeline',title:'Timeline · Almanac',parent:'almanac'},{id:'atlas',title:'Atlas'}
];
const point=(tool,kept,held=0,actionOpens=0,keptActions=null)=>({tool,kept,held,opens:kept+held,actionOpens,keptActions});
const selected={days:4,through:dates[3]};
const breakdown={...selected,from:dates[0],rows:[
  [point('almanac',2),point('sales',1),point('atlas',3)],
  [point('almanac',2,2,2),point('old-id',2)],
  [point('sales',3,1,4,2),point('almanac',1),point('later',4,0,4,0)],
  [point('sales',5,0,5,3),point('almanac',1,0,1,0),point('atlas',1),point('late-action',0,0,0,1)]
].map((tools,i)=>({tools,day:dates[i],actionComplete:i>=2,rule:'original'}))};

test('tool breakdown uses the latest comparable pair of complete dates and can reach back past rule changes',()=>{
  const daily=growthDays(data,period);
  assert.deepEqual(comparisonDates(daily),{days:4,through:dates[4]});
  daily[4].rule='original';
  assert.deepEqual(comparisonDates(daily),selected);
  daily[3].partial=true;
  assert.deepEqual(comparisonDates(daily),{days:2,through:dates[2]});
  daily[1].partial=true;
  assert.equal(comparisonDates(daily),null);
});

test('tool growth merges sections once and keeps unsupported actions distinct from measured zero',()=>{
  const result=growthTools(breakdown,selected,catalog);
  const {all,rows,fresh,lost,both,gain,loss}=result;
  assert.equal(all.before.kept,10);
  assert.equal(all.after.kept,15);
  assert.equal(all.after.held,1);
  assert.equal(all.before.keptActions,null);
  assert.equal(all.after.keptActions,6);
  assert.equal(all.after.actionOpens,14);
  assert.deepEqual([fresh.length,lost.length,both.length,gain.length,loss.length],[1,1,2,2,2]);
  const top=rankedGrowth(rows,'','all','gain')[0];
  assert.equal(top.title,'Almanac');
  assert.equal(top.change,5);
  assert.equal(top.after.keptActions,5);
  assert.equal(top.sections.find(s=>s.id==='sales').row.change,7);
  assert.deepEqual(top.daily.map(d=>d.kept),[3,2,4,6]);
  assert.deepEqual(rankedGrowth(rows,'SALES','gain','opens').map(r=>r.id),['almanac']);
  assert.deepEqual(rankedGrowth(rows,'','actions','actions').map(r=>r.id),['almanac','late-action']);
  assert.equal(rankedGrowth(rows,'','fresh','name')[0].after.keptActions,0);
  assert.equal(rankedGrowth(rows,'atlas','both','loss')[0].after.keptActions,null);
  assert.equal(rankedGrowth(rows,'','lost','loss')[0].id,'old-id');
});

test('a gap blocks growth, dated rule changes remain visible and malformed tools fail closed',()=>{
  const missing={...breakdown,rows:breakdown.rows.slice(1)};
  assert.deepEqual(growthTools(missing,selected,catalog),{missing:1});
  const changed=structuredClone(breakdown);
  changed.rows[2].rule='revised';
  assert.equal(growthTools(changed,selected,catalog).mixed,true);
  for(const bad of [point('site',3), point('a',-1), point('sales',1),
    {...point('a',1),opens:2},point('a',1,0,0,-1)]){
    const invalid=structuredClone(breakdown);
    invalid.rows[0].tools.push(bad);
    assert.throws(()=>growthTools(invalid,selected,catalog));
  }
  assert.throws(()=>growthTools(breakdown,{...selected,through:dates[4]},catalog));
});

test('personal view adjusts only measured counts once and rejects unmarked responses',()=>{
  const query={...period,mine:'hide'};
  const marked={...data,mine:{current:false,retro:true},rows:rows.map((r,i)=>({
    ...r,keptActions:i?1:null,mine:{opens:i>2?1:0,actions:i>2?1:0,estimated:i<3,uncovered:i<3?i:0}
  }))};
  const daily=growthDays(marked,query);
  assert.equal(daily[0].keptActions,null);
  assert.equal(daily[1].mine.uncovered,1);
  assert.equal(daily[3].keptActions,0);
  assert.equal(daily[3].kept,2);
  assert.equal(daily[3].opens,6);
  assert.equal(daily[3].held,3);
  assert.equal(recentGrowth(daily,'kept').later.value,5);
  assert.equal(recentGrowth(growthDays(marked,period),'kept').later.value,7);
  assert.equal(growthDays({...marked,rows:marked.rows.slice(1)},query)[0].kept,null);
  assert.throws(()=>growthDays(data,query));
  for(const mine of [undefined,{opens:4,actions:0,estimated:false,uncovered:0},
    {opens:0,actions:2,estimated:false,uncovered:0},{opens:0,actions:0,estimated:false,uncovered:-1}]){
    const bad=structuredClone(marked);
    bad.rows[3].mine=mine;
    assert.throws(()=>growthDays(bad,query));
  }
});

test('hidden tool visits and late actions reconcile across sections, totals and gaps',()=>{
  const query={...selected,mine:'hide'};
  const packet=structuredClone(breakdown);
  packet.mine={current:true};
  for(const [i,day] of packet.rows.entries()){
    day.mine={opens:i>=2?2:0,actions:i===3?2:i===2?1:0,estimated:i<3,uncovered:i===1?4:0};
    for(const t of day.tools){
      const marked=t.tool==='sales' && i>=2;
      t.mine={opens:marked?2:0,actions:marked || t.tool==='late-action'?1:0};
    }
  }
  const {all,rows}=growthTools(packet,query,catalog);
  assert.equal(all.before.kept,10);
  assert.equal(all.before.mine.uncovered,4);
  assert.equal(all.before.keptActions,null);
  assert.equal(all.after.kept,11);
  assert.equal(all.after.mine.opens,4);
  assert.equal(all.after.keptActions,3);
  assert.equal(all.after.mine.actions,3);
  assert.equal(all.after.held,1);
  assert.equal(all.after.actionOpens,14);
  assert.equal(rows.find(t=>t.id==='late-action').after.keptActions,0);
  assert.equal(rows.find(t=>t.id==='almanac').after.kept,6);
  assert.deepEqual(rankedGrowth(rows,'','hidden','name').map(t=>t.id),['almanac','late-action']);
  assert.equal(growthTools(packet,selected,catalog).all.after.kept,15);
  assert.throws(()=>growthTools(breakdown,query,catalog));
  packet.rows[3].mine.opens=0;
  assert.throws(()=>growthTools(packet,query,catalog));
});

test('short and distributed exclusions reconcile before the personal adjustment',()=>{
  const day={...rows.at(-1),rule:'distributed',opens:479,held:322,distributed:301,kept:157,
    actionIps:14,keptActions:17,actionPartial:true,mine:{opens:3,actions:1,estimated:false,uncovered:0}};
  const packet={...data,rows:[day],mine:{current:false}};
  const result=growthDays(packet,{...period,mine:'hide'}).at(-1);
  assert.deepEqual([result.opens,shortBursts(result),result.distributed,result.mine.opens,result.kept],
    [479,21,301,3,154]);
  assert.deepEqual([result.keptActions,result.actionIps],[16,14]);
  assert.equal(growthDays(packet,period).at(-1).kept,157);
  assert.equal(day.kept,157);
  for(const distributed of [323,1.5,-2])assert.throws(()=>growthDays({...data,rows:[{...day,distributed}]},period));
});

test('earlier dates show a missing distributed check distinctly from a measured zero',()=>{
  const sample=structuredClone(data);
  Object.assign(sample.rows[4],{rule:'distributed',distributed:0});
  const daily=growthDays(sample,period);
  assert.deepEqual([daily[3].distributed,daily[4].distributed],[null,0]);
  assert.deepEqual([shortBursts(daily[3]),shortBursts(daily[4])],[3,4]);
  assert.equal(recentGrowth(daily,'kept'),null);
  assert.equal(shortBursts({...daily[4],distributed:null}),null);
  assert.throws(()=>growthDays({...data,rows:[{...rows[1],distributed:1}]},period));
});

test('distributed counts in sections roll up once, including tools with no remaining opens',()=>{
  const sample=structuredClone(breakdown);
  for(const day of sample.rows.slice(-2)){
    day.rule='distributed';
    for(const row of day.tools)row.distributed=row.held;
  }
  sample.rows[3].tools.push({...point('quiet',0,20),distributed:18});
  const {rows,all,mixed}=growthTools(sample,selected,catalog);
  assert.equal(mixed,true);
  assert.deepEqual(all.daily.map(r=>r.distributed),[null,null,1,18]);
  assert.deepEqual(all.daily.map(shortBursts),[0,2,0,2]);
  assert.equal(all.after.distributed,19);
  assert.equal(all.before.distributed,null);
  assert.equal(all.after.kept,15);
  assert.deepEqual(rankedGrowth(rows,'','distributed','name').map(t=>t.id),['almanac','quiet']);
  sample.rows[3].tools.at(-1).distributed=21;
  assert.throws(()=>growthTools(sample,selected,catalog));
});
