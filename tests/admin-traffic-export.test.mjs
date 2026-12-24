import test from "node:test";
import assert from "node:assert/strict";
import {rankingCsv} from "../admin/traffic-export.mjs";
import {toolTraffic,orderTraffic} from "../admin/tool-traffic.mjs";

const tools = new Map([["one",{title:'Café, "East"',genre:"Data"}],["two",{title:"Two"}]]);
const metric = {
  hours:48,from:"2026-12-03T11:00:00.000Z",through:"2026-12-05T11:00:00.000Z",
  available_from:"2026-12-01T10:00:00.000Z",lifetime:{requestedAt:"2026-12-05T11:00:25.000Z"},
  compare:true,tools:[{tool:"one",views:9},{tool:"two",views:3},{tool:"site",views:200}],
  reach:[{tool:"one",measured:6,estimate:2},{tool:"two",measured:3,estimate:2}],
  breakdown:[{tool:"one",earlier:3,later:6,peak:4,minutes:{987654321:4}},
    {tool:"two",earlier:3,later:0,peak:1,minutes:{987654322:1}}]
};

test("CSV preserves visible sort and filters, percentages use all tool views",()=>{
  const report=toolTraffic(metric,tools);
  const rows=orderTraffic([...report.rows],"loss");
  const csv=rankingCsv(rows,report,metric);
  const [header,first,second,end]=csv.split("\r\n");
  assert.equal(end,"");
  assert.match(header,/"First half views","Second half views","Change in views","Peak minute views"/);
  assert.ok(first.startsWith('1,"Two","two","Other or unlisted",3,25,12,3,100,2,1.5,"Full",3,0,-3,1,'));
  assert.ok(second.startsWith('2,"Café, ""East""","one","Data",9,75,12,6,66.666667,2,3,"Partial",3,6,3,4,'));
  assert.ok(first.endsWith('"'+metric.from+'","'+metric.through+'","Full","'+metric.from+'","'+metric.lifetime.requestedAt+'"'));
  assert.doesNotMatch(csv,/987654|site|minutes|timeline/);
  const filtered=rankingCsv(rows.slice(0,1),report,metric);
  assert.doesNotMatch(filtered,/Café/);
  assert.match(filtered,/,3,25,12,/);
});

test("CSV neutralizes formula text and control characters without changing numeric drops",()=>{
  const report=toolTraffic(metric,tools);
  const rows=[{...report.rows[0],id:"\t=2+2",title:' \r\n+sum(1,2)"',subject:"\u200B＠evil"},
    {...report.rows[1],title:"-1+3"}];
  const csv=rankingCsv(rows,report,metric);
  assert.equal(csv.split("\r\n").length,4);
  assert.ok(csv.includes(`"'   +sum(1,2)""","' =2+2","'\u200B＠evil"`));
  assert.ok(csv.includes(`"'-1+3"`));
  assert.ok(csv.includes(",3,0,-3,1,"));
});

test("unavailable and capped estimates stay blank, distinct from zero coverage",()=>{
  for (const [reach,expected] of [[null,'"","","","","Unavailable"'],[[],'0,0,"","","No coverage"'],
    [[{tool:"one",measured:5,estimate:null}],'5,55.555556,"","","Limit reached"']]) {
    const m={...metric,reach,compare:false,available_from:"2026-12-04T01:00:00.000Z"};
    const report=toolTraffic(m,tools);
    const csv=rankingCsv(report.rows,report,m);
    assert.ok(csv.includes(expected));
    assert.ok(csv.includes('"Partial","'+m.available_from+'"'));
    assert.doesNotMatch(csv,/Change in views/);
  }
});

test("daily history uses inclusive dates and excludes all IP fields",()=>{
  const m={...metric,hours:undefined,days:7,from:"2026-12-01",through:"2026-12-07",available_from:"2026-12-02"};
  const report=toolTraffic(m,tools);
  const csv=rankingCsv(report.rows,report,m);
  assert.match(csv,/"Yesterday views \(UTC\)","Change in views","Peak day views","From UTC","Through date UTC \(inclusive\)"/);
  assert.match(csv,/"2026-12-01","2026-12-07","Partial","2026-12-02"/);
  assert.doesNotMatch(csv,/IP|minute|Estimate/);
});

test("screened export includes its own scope, elapsed coverage and excluded views",()=>{
  const report=toolTraffic(metric,tools);
  const csv=rankingCsv(report.rows,report,{...metric,lifetime:undefined,screening:{
    began:'2026-12-03T13:00:00.000Z',measured:220,included:212,recorded:300,
    requestedAt:'2026-12-05T11:00:25.000Z'}});
  assert.match(csv,/"Traffic filter","All pageviews screened","Pageviews excluded","Unmeasured pageviews"/);
  assert.match(csv,/"Partial","2026-12-03T13:00:00.000Z","2026-12-05T11:00:25.000Z","Detected automation excluded",220,8,80/);
});
