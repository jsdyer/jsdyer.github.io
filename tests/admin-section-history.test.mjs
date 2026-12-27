import test from 'node:test';
import assert from 'node:assert/strict';
import {historyChoices,historyCsv,sectionHistory} from '../admin/traffic-history.mjs';

const catalog=[
  {id:'browserwars',parent:'webhistory',title:'Browser Wars · Web History'},
  {id:'webhistory',title:'Web History'},
  {id:'pluginera',parent:'webhistory',title:'Plugin Era'},
  {id:'reader',title:'Reader'},
  {id:'installer',title:'Install',access:'install'}
];
const ids=['webhistory','browserwars','pluginera'];
const query={tool:'webhistory',window:'48h',days:30,through:'2026-12-30'};
const data=(tool,rows)=>({...query,tool,from:'2026-12-01',rows});
const item=(n,day='2026-12-27')=>({
  day,end:day+'T23:59:00Z',partial:false,opens:n,inputs:1,toolViews:50,
  activeMinutes:2,actionOpens:n,actionSignals:2,actionCovered:1,actionIps:1,
  measured:n,held:1,kept:n-1,estimate:n,peak:n,outsidePeak:0,keptIps:1
});

test('saved counts offer one product, its main view and each section in both admin panels',()=>{
  const choices=historyChoices(catalog);
  assert.deepEqual(choices,historyChoices(new Map(catalog.map(t=>[t.id,t]))));
  assert.deepEqual(choices.map(o=>o.label),['Reader','Web History · All sections',
    'Web History · Main section','Web History · Browser Wars','Web History · Plugin Era']);
  assert.deepEqual(choices[1].ids,ids);
  assert.deepEqual(choices[2].ids,['webhistory']);
  assert.deepEqual(choices[3].ids,['browserwars']);
  assert.equal(new Set(choices.map(o=>o.key)).size,choices.length);
});

test('add only comparable counts, keep site totals once and never sum estimates or peaks',()=>{
  const packets=ids.map((id,i)=>data(id,[{...item(3+i),partial:i===2}]));
  const [row]=sectionHistory(packets,ids,query);
  assert.equal(row.opens,12);
  assert.equal(row.inputs,3);
  assert.equal(row.held,3);
  assert.equal(row.kept,9);
  assert.equal(row.measured,12);
  assert.equal(row.actionSignals,6);
  assert.equal(row.toolViews,50);
  assert.equal(row.partial,true);
  for (const key of ['estimate','actionIps','keptIps','keptActionIps','peak','outsidePeak','activeMinutes']) {
    assert.equal(row[key],null,key);
  }
  const [single]=sectionHistory(packets.slice(0,1),[ids[0]],query);
  assert.equal(single.peak,3);
  assert.equal(single.estimate,3);
  const csv=historyCsv([row],{...query,scope:'all-sections',ids});
  assert.match(csv,/,all-sections,webhistory browserwars pluginera\r\n$/);
});

test('preserve gaps, distinguish explicit zero, reject duplicate tools and mismatched windows',()=>{
  const packets=ids.map(id=>data(id,[item(2)]));
  const zero={day:item(2).day,end:item(2).end,partial:false,opens:0,inputs:0,measured:0,toolViews:50};
  packets[2].rows=[zero];
  assert.equal(sectionHistory(packets,ids,query)[0].opens,4);
  assert.equal(sectionHistory(packets,ids,query)[0].actionSignals,null);
  for (const group of [[],[{...zero,end:zero.day+'T18:00:00Z'}],[{...zero,toolViews:51}]]) {
    packets[2].rows=group;
    assert.deepEqual(sectionHistory(packets,ids,query),[]);
  }
  assert.equal(sectionHistory(packets,[ids[0],ids[1],ids[1]],query),null);
  packets[2].window='7d';
  assert.equal(sectionHistory(packets,ids,query),null);
});
