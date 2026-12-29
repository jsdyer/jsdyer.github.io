import {test} from 'node:test';
import assert from 'node:assert/strict';
import {trafficEvidence, popularityRows, evidenceCsv} from '../admin/drawer-traffic.mjs';
import {minutePulse, toolTraffic} from '../admin/tool-traffic.mjs';
import {addActions, combineEvidence, combineTraffic, comparisonViews, families, matchesName, productRows} from '../admin/traffic-sections.mjs';

const records = [
  {id:'webhistory', title:'Web History'},
  {id:'browserwars', title:'Browser Wars · Web History', parent:'webhistory'},
  {id:'pluginera', title:'Plugin Era', parent:'webhistory'},
  {id:'ferrycountss', title:'Ferry Counts'},
  {id:'harbour', title:'Harbour hour', parent:'ferrycountss', path:'hours/alderney-weekdays/'},
  {id:'solo', title:'Solo'},
  {id:'doctorcompass', title:'Doctor Compass', parent:'directory'}
];
const tools = new Map(records.map(record => [record.id,record]));
const stamp = m => new Date(m * 60000).toISOString();
const window = {hours:1, from:stamp(0), through:stamp(60), available_from:stamp(0)};
const minuteRow = (id,minutes) => {
  const views=Object.values(minutes).reduce((sum,n)=>sum+n,0);
  return {id, minutes, views, pulse:minutePulse(minutes,views,window), measured:views,
    inputs:null, estimate:2, perIp:views/2, peak:Math.max(...Object.values(minutes))};
};
const combine = rows => combineTraffic(rows,window,minutePulse);

test('a product keeps inactive sections, custom paths and historical names without duplicating totals',()=>{
  assert.deepEqual(families(tools).get('ferrycountss'), ['ferrycountss','harbour']);
  const rows=[{id:'browserwars',views:30}, {id:'webhistory',views:55}, {id:'pluginera',views:15},
    {id:'harbour',views:4}, {id:'solo',views:2}, {id:'doctorcompass',views:8}];
  const original=structuredClone(rows);
  const grouped=productRows(rows,tools,'id',combine);
  const history=grouped.find(r=>r.id==='webhistory');
  assert.equal(grouped.length,4);
  assert.equal(grouped.reduce((n,r)=>n+r.views,0),114);
  assert.equal(history.views,100);
  assert.deepEqual(history.sections.map(s=>[s.name,s.row.views]),[
    ['Main section',55],['Browser Wars',30],['Plugin Era',15]
  ]);
  assert.ok(matchesName(history,'browser wars'));
  assert.ok(matchesName(history,'pluginera'));
  assert.ok(!matchesName(history,'harbour'));
  const ferry=grouped.find(r=>r.id==='ferrycountss');
  assert.equal(ferry.views,4);
  assert.deepEqual(ferry.sections.map(s=>s.row?.views??0),[0,4]);
  assert.equal(grouped.find(r=>r.id==='solo').sections,undefined);
  assert.ok(grouped.some(r=>r.id==='doctorcompass'));
  assert.deepEqual(rows,original);
});

test('coincident minutes count once, while five-minute and one-minute peaks use the shared timeline',()=>{
  const main=minuteRow('webhistory',{1:6,10:3,32:1});
  const section=minuteRow('browserwars',{10:4,13:2,50:7});
  const combined=combine([main,section,{views:0}]);
  assert.equal(combined.views,23);
  assert.deepEqual(combined.minutes,{1:6,10:7,13:2,32:1,50:7});
  assert.equal(combined.activeMinutes,5);
  assert.equal(combined.peak,7);
  assert.equal(combined.fiveViews,9);
  assert.equal(combined.outsidePeak,14);
  assert.equal(combined.pulse.bins.reduce((a,b)=>a+b),23);
  assert.equal(combined.inputs,null);
  assert.deepEqual(main.minutes,{1:6,10:3,32:1});
  const partial=combine([main,{...section,pulse:null}]);
  for(const key of ['pulse','minutes','peak','activeMinutes','fiveViews','outsidePeak'])
    assert.ok(partial[key]==null,key);
});

test('dates, peak summaries, unique estimates and ratios cannot be added across active sections',()=>{
  const main={views:7,measured:6,inputs:3,estimate:4,perIp:1.5,overlap:{only:2},
    earlier:5,later:2,delta:-3,peak:6,outsidePeak:1,activeMinutes:4,minutePeak:3,fiveViews:4,outsideFive:3,
    held:2,kept:5,keptIps:3,keptActionIps:1};
  const other={...main,earlier:3,later:4,delta:1};
  const merged=combine([main,other]);
  assert.deepEqual([merged.views,merged.measured,merged.inputs],[14,12,6]);
  assert.deepEqual([merged.earlier,merged.later,merged.delta],[8,6,-2]);
  assert.deepEqual([merged.held,merged.kept],[4,10]);
  for(const key of ['estimate','perIp','overlap','peak','outsidePeak','activeMinutes','minutePeak',
    'fiveViews','outsideFive','keptIps','keptActionIps'])assert.ok(merged[key]==null,key);
  const mixed=combine([main,{views:2,delta:null,kept:null}]);
  for(const key of ['earlier','later','delta','held','kept'])assert.ok(mixed[key]==null,key);
  const single=combine([{views:0,inputs:1},main]);
  assert.deepEqual([single.inputs,single.estimate,single.perIp,single.delta,single.keptIps],[4,4,1.5,-3,3]);
});

test('action signals survive a zero-view section without exposing overlapping address estimates',()=>{
  const main={tool:'webhistory',views:4,opens:4,actionOpens:4,actionSignals:2,actionIps:2,
    weekCovered:2,held:1,kept:3,keptIps:3,keptActionIps:1,signals:[]};
  const delayed={tool:'browserwars',views:0,opens:0,actionOpens:0,actionSignals:1,actionIps:1,
    weekCovered:0,signals:[]};
  assert.deepEqual(addActions([main,delayed]),{actionOpens:4,actionSignals:3,weekCovered:2,actionIps:null});
  assert.equal(addActions([delayed,{actionOpens:4,actionSignals:0,actionIps:0}]).actionIps,1);
  assert.deepEqual(addActions([{actionSignals:null}]),{});
  for(const row of [combine([main,delayed]),combineEvidence([main,delayed])]){
    assert.deepEqual([row.kept,row.actionSignals,row.actionIps],[3,3,null]);
    assert.ok(row.keptActionIps==null,'A second section has actions in this window');
  }
});

test('Data Drawer preserves independent evidence and withholds shared daily peak and IP estimates',()=>{
  const sighting={family:'test',status:'match',views:2,days:1};
  const entry={tool:'webhistory',detail:true,recorded:12,screened:11,flagged:2,known:9,opens:8,
    reloads:1,interactions:4,activeDays:3,viewIps:3,activeMinutes:5,outsidePeak:4,signals:[sighting]};
  const rows=[entry,{...entry,tool:'browserwars'}];
  const [product]=productRows(rows,tools,'tool',combineEvidence);
  assert.equal(product.tool,'webhistory');
  assert.deepEqual([product.recorded,product.screened,product.flagged,product.clear,product.known,
    product.opens,product.reloads,product.interactions],[24,22,4,18,18,16,2,8]);
  assert.deepEqual(product.signals,[sighting,sighting]);
  assert.deepEqual(product.sections.map(s=>s.row?.opens??0),[8,8,0]);
  for(const key of ['viewIps','activeMinutes','activeDays','outsidePeak'])assert.ok(product[key]==null,key);
  assert.equal(combineEvidence([{...entry,screened:0,flagged:0,clear:null}]).clear,null);
});

test('switching product and section views preserves all five traffic filters and excludes site traffic',()=>{
  const catalog=records.map(r=>({...r,access:'browser'}));
  const metrics={from:'2026-12-25',through:'2026-12-25',days:1,
    toolEvidence:['webhistory','browserwars','solo'].map(tool=>({
      tool,recorded:13,screened:12,flagged:3,known:9,opens:7,reloads:2,activeDays:1,interactions:4
    }))};
  for(const [mode,views] of Object.entries({opens:7,clear:9,all:13,automation:3,reloads:2})){
    const packet={...metrics,screening:{mode},
      tools:[...metrics.toolEvidence.map(({tool})=>({tool,views})),{tool:'site',views:97}]};
    const products=toolTraffic(packet,tools), sections=toolTraffic(packet,tools,true);
    assert.equal(products.total,views*3,mode);
    assert.equal(sections.total,products.total,mode);
    assert.equal(products.active.length,2);
    assert.equal(sections.active.length,3);
    assert.equal(products.active[0].id,'webhistory');
    assert.equal(products.active[0].views,views*2);
    assert.equal(sections.active.find(r=>r.id==='browserwars').views,views);
    const drawer=trafficEvidence(packet,catalog);
    assert.equal(drawer.rows.length,2);
    assert.equal(drawer.sectionRows.length,3);
    const row=drawer.rows.find(r=>r.tool==='webhistory');
    assert.deepEqual([row.opens,row.reloads,row.clear,row.flagged,row.recorded],[14,4,18,6,26]);
  }
});

const catalog=records.map(r=>({...r,access:'browser'}));
const evidence=(tool,opens,flagged=0,reloads=0)=>({
  tool, opens, flagged, reloads, recorded:opens+flagged+reloads, screened:opens+flagged+reloads,
  known:opens+reloads, activeDays:opens?1:0, interactions:0
});

test('only sections with selected views affect IP estimates, even when other sections have late actions',()=>{
  for(const [mode,views] of Object.entries({opens:7,clear:9,all:12,automation:3,reloads:2})){
    const late={tool:'pluginera',opens:0,measured:1,estimate:1};
    const sibling=mode==='all'?[]:[mode==='opens'||mode==='clear'?evidence('webhistory',0,4):evidence('webhistory',4)];
    const report={days:1,from:'2026-12-25',through:'2026-12-25',screening:{mode},
      toolEvidence:[...sibling,evidence('browserwars',7,3,2)],
      reach:[{tool:'browserwars',measured:views,estimate:2}],tools:[{tool:'browserwars',views}],
      actionReach:[late],actionReachBegan:'2026-12-24T03:00:00Z'};
    const drawer=trafficEvidence(report,catalog);
    const [product]=popularityRows(drawer);
    const [ranking]=toolTraffic(report,tools).active;
    assert.deepEqual([product.viewIps,product.viewCovered],[ranking.estimate,ranking.measured],mode);
    assert.ok(evidenceCsv(drawer,[product]).includes(',"'+mode+'",2,'+views+','),mode);
    if(!['automation','reloads'].includes(mode))assert.equal(product.actionIps,1);
  }
});

test('Data Drawer merges rolling timestamps, keeps view coverage and never adds distinct IPs',()=>{
  const report={...window,screening:{mode:'opens'},
    toolEvidence:[evidence('webhistory',10),evidence('browserwars',13)],
    tools:[{tool:'webhistory',views:10},{tool:'browserwars',views:13}],
    reach:[{tool:'webhistory',measured:9,estimate:4},{tool:'browserwars',measured:12,estimate:4}],
    breakdown:[{tool:'webhistory',minutes:{1:6,10:3,32:1}},{tool:'browserwars',minutes:{10:4,13:2,50:7}}]};
  const drawer=trafficEvidence(report,catalog);
  const [product]=drawer.rows;
  assert.equal(product.viewCovered,21);
  assert.ok(product.viewIps==null);
  assert.deepEqual([product.activeMinutes,product.minutePeak,product.fiveViews,product.outsideFive],[5,7,9,14]);
  assert.deepEqual(drawer.sectionRows.map(row=>row.activeMinutes),[3,3]);
  assert.ok(!('minutes' in product));
  assert.ok(evidenceCsv(drawer,popularityRows(drawer)).includes(',"opens","",21,5,7,9,14,'));
  for(const minutes of [undefined,{10:4,13:2},{10:4,13:2,61:7}]){
    const [partial]=trafficEvidence({...report,breakdown:[report.breakdown[0],{tool:'browserwars',minutes}],
      reach:report.reach.slice(0,1)},catalog).rows;
    assert.equal(partial.viewCovered,9);
    for(const key of ['viewIps','activeMinutes','minutePeak','fiveViews','outsideFive'])assert.ok(partial[key]==null,key);
  }
});


test('GitHub comparison includes all sections for a product and only its own views for a section',()=>{
  const rows=[{tool:'webhistory',views:3},{tool:'browserwars',views:2},{tool:'pluginera',views:1},
    {tool:'harbour',views:5},{tool:'site',views:100}];
  assert.deepEqual(comparisonViews('webhistory',records,rows),{main:3,total:6,count:3});
  assert.deepEqual(comparisonViews('browserwars',records,rows),{main:2,total:2,count:1});
  assert.deepEqual(comparisonViews('ferrycountss',records,rows),{main:0,total:5,count:2});
  assert.deepEqual(comparisonViews('solo',records,rows),{main:0,total:0,count:1});
});

test('overlap across sections remains available without counting a shared IP twice for the product',()=>{
  const ids=['webhistory','browserwars'];
  const breadth={total:1,measured:2,bands:[0,1,0,0,0],singleTools:2,singleAudience:1,
    rows:ids.map(tool=>({tool,measured:1,only:0,other:1}))};
  const metrics={...window,tools:ids.map(tool=>({tool,views:1})),breadth};
  const grouped=toolTraffic(metrics,tools);
  assert.equal(grouped.sectionBreadth.total,1);
  assert.equal(grouped.breadth,null);
  assert.ok(grouped.active[0].overlap==null);
  assert.equal(grouped.active[0].views,2);
  const separate=toolTraffic(metrics,tools,true);
  assert.equal(separate.breadth.total,1);
  assert.equal(separate.active[0].overlap.other,1);
  const invalid=toolTraffic({...metrics,breadth:{...breadth,measured:3}},tools);
  assert.equal(invalid.sectionBreadth,null);
  assert.equal(invalid.breadth,null);
});
