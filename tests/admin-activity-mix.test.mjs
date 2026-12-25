import {test} from "node:test";
import assert from "node:assert/strict";
import {minutePulse,viewMix,toolTraffic,orderTraffic,trafficFields} from "../admin/tool-traffic.mjs";
import {rankingCsv} from "../admin/traffic-export.mjs";

const iso=m=>new Date(m*60000).toISOString();
const window={hours:1,from:iso(0),through:iso(60),available_from:iso(0)};

test("the same ten views can be new addresses, more tools or repeats",()=>{
  const one=(only,other)=>({only,other});
  const describe=(total,bands,rows)=>viewMix({measured:10,total,bands,rows});
  assert.deepEqual(describe(10,[10,0,0,0,0],[one(10,0)]),
    {first:10,additional:0,repeats:0,toolsPerIp:1,viewsPerToolIp:1});
  assert.equal(describe(1,[1,0,0,0,0],[one(1,0)]).repeats,9);
  assert.equal(describe(1,[0,0,0,1,0],Array(10).fill(one(0,1))).additional,9);
  assert.deepEqual(describe(3,[1,2,0,0,0],[one(1,2),one(0,2)]),
    {first:3,additional:2,repeats:5,toolsPerIp:5/3,viewsPerToolIp:2});
  assert.equal(describe(3,[1,2,0,0,0],[one(1,2),one(0,1)]),null);
  assert.equal(describe(1,[0,0,0,0,1],[one(0,1)]),null);
  assert.equal(viewMix(null),null);
});

test("a rolling five minutes crosses chart and hour boundaries, retaining earliest ties",()=>{
  const m={...window,hours:2,through:iso(120)};
  const result=minutePulse({1:1,58:4,62:2,63:1,119:6},14,m);
  assert.deepEqual([result.active,result.covered,result.five,result.at],[5,120,6,58]);
  assert.deepEqual(result.bins,[1,0,0,0,0,4,3,0,0,0,0,6]);
  assert.equal(minutePulse({1:1,6:2},3,window).five,2);
  assert.equal(minutePulse({1:1,6:2},3,window).at,2);
  assert.equal(minutePulse({1:5},5,window).at,0);
});

test("incomplete maps never become measured zeroes or an invented five minutes",()=>{
  for(const bad of [null,[],{x:1},{"01":1},{3:2},{60:1},{0:-1,3:2}])
    assert.equal(minutePulse(bad,1,window),null);
  assert.equal(minutePulse({3:1},1,{...window,days:1,hours:undefined}),null);
  const m={...window,available_from:iso(56)};
  const partial=minutePulse({56:1,59:1},2,m);
  assert.equal(partial.covered,4);
  assert.equal(partial.active,2);
  assert.equal(partial.five,null);
  assert.equal(partial.bins[0],null);
  assert.equal(minutePulse({55:1},1,m),null);
});

test("tools can rank differently by activity and burst size, with the same aggregates in CSV",()=>{
  const m={...window,tools:[{tool:"x",views:10},{tool:"y",views:3},{tool:"z",views:11}],
    breakdown:[{tool:"x",peak:8,minutes:{16:8,18:2}},{tool:"y",peak:1,minutes:{2:1,7:1,42:1}}]};
  const report=toolTraffic(m,new Map());
  assert.equal(orderTraffic([...report.rows],"activeMinutes")[0].id,"y");
  assert.deepEqual(orderTraffic([...report.rows],"fiveViews").map(r=>r.id),["x","y","z"]);
  assert.deepEqual(orderTraffic([...report.rows],"outsidePeak").map(r=>[r.id,r.outsidePeak]),
    [["y",2],["x",0],["z",null]]);
  assert.equal(report.outsideLabel,"Outside busiest 5 min");
  assert.ok(trafficFields(report,m).columns.includes("Active minutes"));
  const csv=rankingCsv(report.rows,report,m);
  assert.match(csv,/8,2,60,10,100,"1970-01-01T00:14:00.000Z"/);
  assert.deepEqual(csv.trim().split("\r\n").map(line=>line.split(",").at(-1)),
    ['"Outside busiest 5 min (views)"','""','0','2']);
  assert.doesNotMatch(csv,/minutes":|\{16/);
});

test("the daily ranking removes only one peak day and leaves incomplete rows unranked",()=>{
  const daily={days:3,from:"2026-12-23",through:"2026-12-25",available_from:"2026-12-23",
    tools:[{tool:"a",views:22},{tool:"b",views:12},{tool:"c",views:9}],
    breakdown:[{tool:"a",peak:22},{tool:"b",peak:6},{tool:"c",peak:2}]};
  const report=toolTraffic(daily,new Map());
  assert.equal(report.outsideLabel,"Outside busiest day");
  assert.deepEqual(orderTraffic([...report.rows],"outsidePeak").map(r=>[r.id,r.outsidePeak]),
    [["b",6],["a",0],["c",null]]);
  assert.equal(report.total,43);
  for(const patch of [{days:1},{available_from:daily.through},{screening:{began:"2026-12-25T01:00:00Z"}}]){
    assert.equal(toolTraffic({...daily,...patch},new Map()).outsideLabel,null);
  }
  const partial={...window,available_from:iso(55),tools:[{tool:"a",views:1}],
    breakdown:[{tool:"a",peak:1,minutes:{56:1}}]};
  assert.equal(toolTraffic(partial,new Map()).outsideLabel,null);
});
