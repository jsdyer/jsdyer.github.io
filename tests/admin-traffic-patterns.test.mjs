import test from "node:test";
import assert from "node:assert/strict";
import {dailyPatterns, breakdownBySlot} from "../admin/traffic-patterns.mjs";

const metrics = {from:"2026-12-23T15:53:00Z",through:"2026-12-23T16:53:00Z",
  available_from:"2026-12-23T16:11:00Z",tools:[{tool:"site",views:2}]};
const start = Date.parse(metrics.from)/60000;
const tools = [
  {title:"Alpha",views:5,minutes:{[start+18]:1,[start+29]:2,[start+30]:2}},
  {title:"Beta",views:4,minutes:{[start+44]:4}},
];
const slots = [null,4,7,0].map(views=>({views}));

test("rolling drilldown aligns with a non-clock start, retains missing and zero slots and separates site traffic",()=>{
  const rows = breakdownBySlot(slots,tools,metrics,15);
  assert.deepEqual(rows.map(r=>r.site),[null,1,1,0]);
  assert.deepEqual(rows[2].tools,[{title:"Beta",views:4},{title:"Alpha",views:2}]);
  assert.equal(rows[1].tools[0].views,3);
  assert.deepEqual(rows[3].tools,[]);
});
test("incomplete, inconsistent and out-of-range minute reports do not create false rankings",()=>{
  for (const bad of [{}, {[start+17]:5},{[start+60]:5}, {[start+18]:-1}, undefined])
    assert.equal(breakdownBySlot(slots,[{...tools[0],minutes:bad},tools[1]],metrics,15),null);
  assert.equal(breakdownBySlot(slots,tools,{...metrics,tools:[]},15),null);
  assert.equal(breakdownBySlot(slots,tools,metrics,5),null);
  assert.equal(breakdownBySlot(slots,tools,{...metrics,available_from:null},15),null);
});
const days = counts => counts.map((views,i)=>({label:new Date(Date.UTC(2026,11,7+i)).toISOString().slice(0,10),views}));
test("completed days include zero counts, remove unavailable days and today, and compare equal periods",()=>{
  const data = dailyPatterns(days([null,0,10,50,12,10000]));
  assert.deepEqual(data.stats,{n:4,mean:18,median:11});
  assert.equal(data.weekdays[0],null);
  assert.equal(data.weekdays[1].mean,0);
  assert.equal(data.span,2);
  assert.equal(data.prev.views,10);
  assert.equal(data.recent.views,62);
  assert.equal(dailyPatterns(days([null,1,2])),null);
});
test("two full weeks align weekdays, the latest day in progress never contributes",()=>{
  const report = dailyPatterns(days([...Array(7).fill(3),...Array(7).fill(9),5000]));
  assert.equal(report.span,7);
  assert.equal(report.prev.views,21);
  assert.equal(report.recent.views,63);
  assert.deepEqual(report.weekdays[0],{n:2,mean:6,median:6});
});
