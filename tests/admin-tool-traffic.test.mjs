import test from "node:test";
import assert from "node:assert/strict";
import {toolTraffic,orderTraffic,trafficFields} from "../admin/tool-traffic.mjs";
import {isWatchdogRun,runLabel} from "../admin/activity.mjs";

const tools=new Map([["atip",{title:"Requests"}],["zero",{title:"Quiet tool"}]]);
const metric={hours:48,compare:true,tools:[{tool:"site",views:980},{tool:"atip",views:100},{tool:"other",views:15}],
  breakdown:[{tool:"atip",earlier:10,later:90,peak:22},{tool:"other",earlier:15,later:0,peak:3}],
  reach:[{tool:"atip",measured:12,estimate:2},{tool:"other",measured:15,estimate:12}]};

test("partial ratios use covered views only, site pages stay out of rankings and totals",()=>{
  const r=toolTraffic(metric,tools);
  assert.deepEqual([r.total,r.measured,r.earlier,r.later,r.leaders],[115,27,25,90,115]);
  assert.equal(r.rows[0].perIp,6);
  assert.deepEqual(orderTraffic([...r.rows],"loss").map(r=>r.id),["other","atip","zero"]);
  assert.equal(orderTraffic([...r.rows],"estimate")[0].id,"other");
  assert.equal(orderTraffic([...r.rows],"perIp")[0].id,"atip");
  assert.equal(orderTraffic([...r.rows],"peak")[0].id,"atip");
  assert.equal(r.rows[2].estimate,null);
  assert.equal(r.rows[2].delta,null);
  assert.equal(trafficFields(r,metric).columns.length,7);
});

test("daily history, incomplete rollouts and missing reach never manufacture IP counts",()=>{
  const multi=toolTraffic({...metric,hours:undefined,days:7},tools);
  assert.equal(multi.measured,0);
  assert.ok(!trafficFields(multi,{days:7}).columns.some(s=>s.includes("IP")));
  for(const reach of [null,undefined,[],[{tool:"atip",measured:101,estimate:10}],[{tool:"atip",measured:15,estimate:20}]]){
    const report=toolTraffic({...metric,reach,compare:false},tools);
    assert.equal(report.rows[0].perIp,null);
    assert.equal(report.rows[0].estimate,null);
    assert.equal(report.compare,false);
  }
});

test("watchdog dispatches require both the bot and workflow_dispatch",()=>{
  const actor={login:"jsdyer-coolcode-watchdog[bot]"};
  assert.ok(isWatchdogRun({event:"workflow_dispatch",actor}));
  assert.equal(isWatchdogRun({event:"workflow_dispatch",actor:{login:"someone"}}),false);
  assert.equal(isWatchdogRun({event:"schedule",actor}),false);
  assert.equal(runLabel({event:"schedule"}),"GitHub schedule");
  assert.match(runLabel({event:"schedule",path:".github/workflows/schedule-guard.yml"}),/Schedule guard/);
});

import {busyHour} from "../admin/tool-traffic.mjs";
test("the busiest hour spans clock boundaries and uses only covered minutes",()=>{
  const iso=m=>new Date(m*60000).toISOString();
  const window={from:iso(0),through:iso(120),available_from:iso(0)};
  const row={minutes:{0:4,54:10,61:15,113:6,119:2}, views:37};
  assert.deepEqual(busyHour(row,window),{at:54,width:60,best:31,active:5});
  assert.equal(busyHour({...row,views:39},window),null);
  assert.deepEqual(busyHour({minutes:{115:1},views:1},{...window,available_from:iso(113)}),
    {at:113,width:7,best:1,active:1});
  assert.equal(busyHour({minutes:{65:2},views:2},window).at,6);
});

test("one address can cover several tools, with partial tools excluded from the example",()=>{
  const breadth={total:1,measured:3,bands:[0,0,1,0,0],singleTools:2,singleAudience:1,
    rows:["a","b","c"].map(tool=>({tool,measured:1,only:0,other:1}))};
  const data={hours:1,breadth,tools:[{tool:"a",views:1},{tool:"b",views:1},{tool:"c",views:2}]};
  const report=toolTraffic(data,new Map());
  assert.equal(report.breadth.singleAudience,1);
  assert.equal(report.active.find(row=>row.id==="c").overlap.other,1);
  for(const patch of [{total:3},{singleTools:3},{measured:4},{rows:breadth.rows.concat(breadth.rows[0])}]){
    assert.equal(toolTraffic({...data,breadth:{...breadth,...patch}},new Map()).breadth,null);
  }
});
