import assert from 'node:assert/strict';
import test from 'node:test';
import {website, catalogue, github} from '../admin/drawer-model.mjs';

const item = (id, genre, access='browser', source=id) =>
  ({id,genre,access,source:'https://github.com/jsdyer/'+source});
const tools = [item('one','Art'),item('two','News'),item('three','News'),item('four','Art','install','one/tree/main/four')];
const report = {
  from:'2026-01-01',through:'2026-01-07',days:7,available_from:'2026-01-03',totalViews:22,
  daily:[{day:'2026-01-03',views:4},{day:'2026-01-05',views:6},{day:'2026-01-07',views:12}],
  lifetime:{tools:850,site:155,views:1005,outside:983},
  tools:[{tool:'one',views:5},{tool:'two',views:2},{tool:'three',views:1},{tool:'site',views:12},{tool:'retired-id',views:2}],
  sitePages:[{id:'hidden-page',views:12}],reach:[{estimate:8}],experiments:[{id:'hidden-id'}],
};
const pick=(model,id)=>model.charts.find(r=>r.id===id);
const values=(model,id)=>pick(model,id).rows.map(r=>r.value);

test('calendar distinguishes unavailable, quiet and incomplete days and checks counter milestones',()=>{
  const model=website(report,tools);
  assert.deepEqual(values(model,'daily'),[4,0,6,0,12]);
  assert.equal(pick(model,'daily').rows.at(-1).partial,true);
  assert.match(pick(model,'daily').insight,/2026-01-05.*6 views/);
  assert.deepEqual(values(model,'total'),[4,4,10,10,22]);
  assert.match(pick(model,'total').insight,/1,000 all-time views on 2026-01-07/);
  assert.deepEqual(model.metrics.map(r=>r[0]),[22,1005,3]);
  const unknown=website({...report,lifetime:{...report.lifetime,outside:0}},tools);
  assert.doesNotMatch(pick(unknown,'total').insight,/all-time/);
  assert.equal(unknown.metrics[1][0],10);
});

test('subjects and the halfway curve only include active listed browser tools, without internal identifiers',()=>{
  const model=website(report,tools);
  assert.deepEqual(values(model,'subjects'),[5,3]);
  assert.deepEqual(values(model,'share'),[5,7,8]);
  assert.match(pick(model,'share').insight,/1 of the 3 active tools/);
  assert.doesNotMatch(JSON.stringify(model),/hidden-page|"reach":|"estimate":|retired-id|hidden-id/);
  const quiet=website({...report,tools:[{tool:'site',views:22}]},tools);
  assert.equal(values(quiet,'share').length,0);
  assert.doesNotMatch(JSON.stringify(quiet),/NaN|Infinity/);
});

test('inconsistent, duplicated, missing and malformed coverage never become a usable trend',()=>{
  for (const change of [{available_from:null},{available_from:'2026-01-04'},{totalViews:21},{days:6},{from:'2026-02-30'},
    {daily:[]},{daily:[...report.daily,{day:'2026-01-05',views:0}]},{tools:[...report.tools,{tool:'site',views:0}]}]) {
    assert.throws(()=>website({...report,...change},tools));
  }
});

test('one repository may host both browser and install-only tools',()=>{
  const model=catalogue(tools);
  assert.deepEqual(model.metrics.map(r=>r[0]),[4,3,1]);
  assert.deepEqual(values(model,'shared'),[2]);
  assert.deepEqual(values(model,'all'),[2,2]);
  assert.deepEqual(values(model,'browser'),[2,1]);
  assert.deepEqual(values(model,'install'),[1]);
});

test('public repository charts include empty months and preserve unknowns',()=>{
  const rows=[
    {language:'Python',created:'2025-11-30',pushed:'2026-02-01',stars:3,forks:1},
    {language:'Python',created:'2026-01-12',pushed:'2026-01-25',stars:2,forks:0},
    {language:null,created:null,pushed:null,stars:0,forks:0},
  ];
  const model=github({rows,expected:4},'2026-02-01');
  assert.match(model.source,/3 of 4/);
  assert.deepEqual(model.metrics.map(r=>r[0]),[3,5,1]);
  assert.deepEqual(values(model,'history'),[1,1,2,2]);
  assert.deepEqual(values(model,'languages'),[2,1]);
  assert.deepEqual(values(model,'pushes'),[1,0,1,0,0,1]);
  assert.equal(values(model,'created').length,60);
  assert.equal(values(model,'created').reduce((a,b)=>a+b),1);
  assert.throws(()=>github({rows:[],expected:1},'2026-02-01'));
});
