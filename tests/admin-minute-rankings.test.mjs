import {test} from "node:test";
import assert from "node:assert/strict";
import {toolTraffic,orderTraffic,trafficFields} from "../admin/tool-traffic.mjs";
import {trafficEvidence,popularityRows,evidenceCsv} from "../admin/drawer-traffic.mjs";
import {rankingCsv} from "../admin/traffic-export.mjs";
import {dailyMinutes,minuteValues,minuteLabels} from "../admin/minute-rankings.mjs";
import {rankingHelp} from "../admin/ranking-help.mjs";

const catalog=["map","prices","archive"].map(id=>({id,title:id,access:"browser"}));
const tools=new Map(catalog.map(row=>[row.id,row]));
const report={
  days:7,from:"2026-12-20",through:"2026-12-26",available_from:"2026-12-20",screening:{mode:"opens"},
  tools:[{tool:"map",views:15},{tool:"prices",views:14},{tool:"archive",views:21}],
  breakdown:[{tool:"map",peak:15},{tool:"prices",peak:10},{tool:"archive",peak:21}],
  minuteSummary:[{tool:"map",active:15,peak:1,five:1},{tool:"prices",active:5,peak:7,five:10}]
};
report.toolEvidence=report.tools.map(({tool,views},i)=>({tool,recorded:views,screened:views,known:views,opens:views,
  flagged:0,reloads:0,interactions:0,activeDays:tool==="prices"?2:1,busiestDay:report.breakdown[i].peak}));

test("seven UTC dates retain independent minute and daily comparisons in both reports",()=>{
  const model=toolTraffic(report,tools),drawer=trafficEvidence(report,catalog);
  const {sorts,columns}=trafficFields(model,report);
  const help=rankingHelp(report,model);
  assert.equal(model.hasPulse,false);
  assert.ok(model.hasMinuteSummary);
  assert.equal(columns.filter(label=>label==="Active minutes").length,1);
  assert.ok(columns.includes("Peak day")&&columns.includes("Outside busiest day"));
  assert.equal(new Set(sorts.map(([,name])=>name)).size,sorts.length);
  for(const [key,first] of [["minutePeak","prices"],["outsideFive","map"],["activeMinutes","map"],
    ["fiveViews","prices"],["outsidePeak","prices"]]) {
    assert.ok(sorts.some(([id])=>id===key));
    assert.ok(help.sorts[key]);
    const ordered=orderTraffic([...model.rows],key);
    assert.equal(ordered[0].id,first);
    assert.equal(popularityRows(drawer,key)[0].tool,first);
    if(key!=="outsidePeak")assert.equal(ordered.at(-1).id,"archive");
  }
  assert.equal(orderTraffic([...model.rows],"peak")[0].id,"archive");
  assert.deepEqual(minuteValues(model.rows.find(r=>r.id==="archive")),[null,null,null,null]);
  assert.deepEqual(minuteValues(drawer.rows.find(r=>r.tool==="prices")),[5,7,10,4]);
  assert.equal(minuteLabels(drawer.rows.find(r=>r.tool==="map"),"outsideFive")[0],"14 outside");
  for(const csv of [rankingCsv(model.rows,model,report),evidenceCsv(drawer,drawer.rows)]){
    assert.match(csv,/"Active minutes","Peak minute views","Busiest five minutes \(views\)","Outside busiest 5 min \(views\)"/);
    assert.doesNotMatch(csv,/Covered minutes|five minutes start|minuteSummary/);
  }
});

test("missing, duplicate, contradictory or out-of-scope minute counts never become measured zeros",()=>{
  const one=report.minuteSummary[0];
  for(const change of [{days:8},{days:1},{hours:48},{screening:{mode:"clear"}},{minuteSummary:null},
    {minuteSummary:[one,one]},...[{active:0},{active:16},{peak:2},{five:6},{five:0},{five:1.1}]
      .map(fields=>({minuteSummary:[{...one,...fields}]}))]){
    const input={...report,...change};
    assert.equal(dailyMinutes(input).size,0);
    assert.equal(toolTraffic(input,tools).hasMinuteSummary,false);
  }
});

test("Data Drawer derives the same counts as the rolling minute report without retaining its minute map",()=>{
  const stamp=m=>new Date(m*60000).toISOString();
  const input={hours:48,from:stamp(0),through:stamp(2880),available_from:stamp(0),screening:{mode:"opens"},
    tools:report.tools,toolEvidence:report.toolEvidence,breakdown:[
      {tool:"map",peak:8,minutes:{58:8,62:2,1300:5}},
      {tool:"prices",peak:3,minutes:{58:3}}]};
  const drawer=trafficEvidence(input,catalog),model=toolTraffic(input,tools);
  const map=drawer.rows.find(r=>r.tool==="map"),admin=model.rows.find(r=>r.id==="map");
  assert.deepEqual(minuteValues(map),[3,8,10,5]);
  assert.deepEqual(minuteValues(map),[admin.activeMinutes,admin.peak,admin.fiveViews,admin.outsidePeak]);
  assert.equal("minutes" in map,false);
  assert.equal(popularityRows(drawer,"minutePeak")[0].tool,"map");
  assert.deepEqual(minuteValues(drawer.rows.find(r=>r.tool==="prices")),[null,null,null,null]);
});
