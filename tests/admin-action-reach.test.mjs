import test from 'node:test';
import assert from 'node:assert/strict';
import {toolTraffic,orderTraffic,trafficFields} from '../admin/tool-traffic.mjs';
import {rankingCsv} from '../admin/traffic-export.mjs';
import {trafficEvidence,popularityRows,evidenceCsv} from '../admin/drawer-traffic.mjs';

const catalog=['sky','sea','wood','ice','noticeguide'].map(id=>({id,title:id,access:'browser'}));
const listings=new Map(catalog.map(t=>[t.id,t]));
const traffic=(tool,n)=>({tool,recorded:n,screened:n,flagged:0,known:n,opens:n,reloads:0,interactions:n,activeDays:3});
const report={
  from:'2026-12-26T18:05:00.000Z',through:'2026-12-28T18:05:00.000Z',hours:48,
  tools:[{tool:'sky',views:5},{tool:'sea',views:7},{tool:'wood',views:20}],
  toolEvidence:[traffic('sky',5),traffic('sea',7),traffic('wood',20)],
  actionReachBegan:'2026-12-27T11:43:00.000Z',
  actionReach:[
    {tool:'sky',opens:4,measured:3,estimate:2,secret:'do-not-save'},
    {tool:'sea',opens:5,measured:0,estimate:0},
    {tool:'ice',opens:0,measured:1,estimate:1}
  ]
};

test('an action may arrive without a pageview and measured zero sorts above unknown',()=>{
  for(const mode of ['all','clear','opens']){
    const input={...report,screening:mode==='all'?undefined:{mode}};
    const model=toolTraffic(input,listings);
    assert.equal(model.total,32);
    assert.equal(model.active.length,3);
    assert.equal(model.hasActions,true);
    assert.ok(trafficFields(model,input).sorts.some(([k])=>k==='actionIps'));
    const ranked=orderTraffic([...model.rows],'actionIps');
    const expected=[['sky',2],['ice',1],['sea',0],['wood',null]];
    assert.deepEqual(ranked.map(t=>[t.id,t.actionIps]),[...expected,['noticeguide',null]]);
    const drawer=trafficEvidence(input,catalog);
    assert.equal(drawer.hasPeak,false);
    const cards=popularityRows(drawer,'actionIps');
    assert.deepEqual(cards.map(t=>[t.tool,t.actionIps??null]),expected);
    for(const csv of [rankingCsv(ranked,model,input),evidenceCsv(drawer,cards)]){
      const lines=csv.trim().split('\r\n').map(line=>line.split(','));
      assert.ok(lines.every(line=>line.length===lines[0].length));
      const index=lines[0].findIndex(title=>title.includes('Estimated unique IPs with a meaningful action'));
      assert.ok(index>0);
      assert.deepEqual(lines.slice(1,5).map(row=>row.slice(index,index+3)),
        [['2','3','4'],['1','1','0'],['0','0','5'],['""','""','""']]);
      assert.match(lines[0].join(','),/Until UTC \(exclusive\)/);
      assert.doesNotMatch(csv,/do-not-save/);
    }
    assert.doesNotMatch(JSON.stringify(drawer),/do-not-save/);
    assert.doesNotMatch(evidenceCsv(drawer,cards,'',true),/meaningful action/);
  }
});

test('unavailable, inconsistent and narrow breakdowns never masquerade as measured action totals',()=>{
  const row=report.actionReach[0];
  for(const patch of [
    {actionReach:null},{actionReach:undefined},{actionReachBegan:null},{actionReachBegan:'bad'},
    {actionReach:[row,row]},{actionReach:[{...row,estimate:0}]},{actionReach:[{...row,estimate:4}]},
    {actionReach:[{...row,opens:-1}]},{actionReach:[{...row,tool:'noticeguide'}]},
    {screening:{mode:'automation'}},{screening:{mode:'reloads'}},
    {hours:undefined,days:7,from:'2026-12-22',through:'2026-12-28'}
  ]){
    const data={...report,...patch};
    const main=toolTraffic(data,listings), drawer=trafficEvidence(data,catalog);
    assert.equal(main.hasActions,false);
    assert.equal(drawer.hasActions,false);
    assert.equal(drawer.rows.length,3);
    assert.doesNotMatch(rankingCsv(main.rows,main,data)+evidenceCsv(drawer,drawer.rows),/meaningful action/);
  }
  const waiting={...report,actionReach:[],actionReachBegan:null};
  assert.ok(toolTraffic(waiting,listings).hasActions);
  assert.ok(trafficEvidence(waiting,catalog).hasActions);
  assert.ok(toolTraffic(waiting,listings).rows.every(r=>r.actionIps===null));
  const today={...report,hours:undefined,days:1,from:'2026-12-28',through:'2026-12-28'};
  assert.ok(toolTraffic(today,listings).hasActions);
  const capped=toolTraffic({...today,actionReach:[{...row,estimate:null}]},listings);
  assert.equal(capped.rows.find(r=>r.id==='sky').actionIps,null);
  assert.equal(trafficEvidence({...report,through:'2026-12-28T18:06:00Z'},catalog),null);
  assert.equal(trafficEvidence({...report,from:'2026-12-26T00:00:00Z',through:'2026-12-28T00:00:00Z'},catalog),null);
});

test('weekly partial IP estimates and longer action totals are distinct in both rankings and CSVs',()=>{
  const data={...report,hours:undefined,days:7,from:'2026-12-22',through:'2026-12-28',
    weeklyBegan:'2026-12-27T15:00:00.000Z',
    dailyActions:[{tool:'sky',opens:4,measured:3},{tool:'sea',opens:2,measured:0},{tool:'ice',opens:1,measured:1}],
    weeklyActionReach:[{tool:'sky',covered:2,estimate:1},{tool:'sea',covered:0,estimate:0},{tool:'ice',covered:0,estimate:null}],
    weekViews:[{tool:'sky',estimate:3,measured:4}]};
  const main=toolTraffic(data,listings),drawer=trafficEvidence(data,catalog);
  assert.equal(main.hasActionIps,true);assert.equal(drawer.hasActionIps,true);
  assert.equal(main.rows.find(r=>r.id==='sky').perIp,4/3);
  assert.equal(drawer.rows.find(r=>r.tool==='sky').viewIps,3);
  assert.equal(drawer.rows.find(r=>r.tool==='ice').actionIps,null);
  assert.equal(main.rows.find(r=>r.id==='sea').actionIps,0);
  assert.ok(trafficFields(main,data).sorts.some(([k])=>k==='actionIps'));
  for(const csv of [rankingCsv(main.rows,main,data),evidenceCsv(drawer,drawer.rows)]){
    assert.match(csv,/Actions covered by weekly IP estimate/);
    assert.match(csv,/Weekly IP counting began UTC/);
  }
  const long={...data,days:30,from:'2026-11-29',weeklyActionReach:undefined,weeklyBegan:undefined,weekViews:undefined};
  const model=toolTraffic(long,listings),cards=trafficEvidence(long,catalog);
  assert.equal(model.hasActionIps,false);assert.equal(cards.hasActionIps,false);
  assert.equal(popularityRows(cards,'actionSignals')[0].actionSignals,3);
  assert.ok(trafficFields(model,long).sorts.some(([k])=>k==='actionSignals'));
  for(const csv of [rankingCsv(model.rows,model,long),evidenceCsv(cards,cards.rows)]){
    assert.match(csv,/First meaningful actions by action time/);
    assert.doesNotMatch(csv,/Estimated unique IPs with a meaningful action/);
  }
  assert.equal(toolTraffic({...data,weeklyBegan:'invalid'},listings).hasActionIps,false);
  assert.equal(trafficEvidence({...data,screening:{mode:'reloads'}},catalog).hasActions,false);
});

test('incomplete weekly estimates leave independently counted actions intact without partial IP data',()=>{
  const sky={tool:'sky',covered:3,estimate:2}, sea={tool:'sea',covered:0,estimate:0};
  for(const weeklyActionReach of [[sky],[sky,sky],[sky,null],[sky,{...sea,covered:2}],[sky,sea,sea]]){
    const data={...report,hours:undefined,days:7,from:'2026-12-22',through:'2026-12-28',
      weeklyBegan:'2026-12-27T15:00:00.000Z',weeklyActionReach,
      dailyActions:[{tool:'sky',opens:4,measured:3},{tool:'sea',opens:2,measured:0}]};
    const main=toolTraffic(data,listings),drawer=trafficEvidence(data,catalog);
    for(const model of [main,drawer]){
      assert.equal(model.hasActions,true);
      assert.equal(model.hasActionIps,false);
      const row=model.rows.find(r=>(r.id||r.tool)==='sky');
      assert.deepEqual([row.actionSignals,row.actionOpens,row.actionIps,row.weekCovered],[3,4,null,undefined]);
    }
    for(const csv of [rankingCsv(main.rows,main,data),evidenceCsv(drawer,drawer.rows)]){
      assert.match(csv,/First meaningful actions by action time/);
      assert.doesNotMatch(csv,/Estimated unique IPs with a meaningful action|Weekly IP counting began/);
    }
  }
});

test('invalid optional IP and burst rows cannot take down pageview and action reports',()=>{
  const sky={tool:'sky',measured:5,estimate:2},sea={tool:'sea',measured:6,estimate:null};
  for(const reach of [[sky,sea,{...sky,estimate:1}],[null,sea],[{...sky,estimate:7},sea]]){
    const data={...report,screening:{mode:'opens'},reach,burstReview:[null]};
    const main=toolTraffic(data,listings),drawer=trafficEvidence(data,catalog);
    const skyRank=main.rows.find(t=>t.id==='sky'), skyCard=drawer.rows.find(t=>t.tool==='sky');
    const seaRank=main.rows.find(t=>t.id==='sea'), seaCard=drawer.rows.find(t=>t.tool==='sea');
    assert.deepEqual([skyRank.views,skyRank.actionSignals,skyCard.opens,skyCard.actionSignals],[5,3,5,3]);
    assert.equal(skyRank.measured,0);
    assert.ok(skyCard.viewCovered==null);
    assert.deepEqual([seaRank.measured,seaRank.estimate,seaCard.viewCovered,seaCard.viewIps],[6,null,6,null]);
  }
});
