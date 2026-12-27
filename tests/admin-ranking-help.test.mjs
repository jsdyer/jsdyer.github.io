import test from "node:test";
import assert from "node:assert/strict";
import {rankingHelp,burstLabels} from "../admin/ranking-help.mjs";
import {trafficFields} from "../admin/tool-traffic.mjs";
import {filters,filterHelp,isBreakdown} from "../admin/traffic-filter.mjs";

test("compound burst cells lead with the selected metric and keep zero separate from unknown",()=>{
  const sample={kept:7,keptIps:1,keptActionIps:null};
  assert.deepEqual(burstLabels(sample,"views"),["7 opens","≈1 IP","— action IPs"]);
  assert.deepEqual(burstLabels(sample,"keptIps"),["≈1 IP","7 opens","— action IPs"]);
  assert.deepEqual(burstLabels({...sample,keptActionIps:0},"keptActionIps"),["0 action IPs","7 opens","≈1 IP"]);
});

test("each offered column and sort has a definition for the active traffic filter and period",()=>{
  for(const mode of filters.keys())for(const period of [{hours:48},{days:7},{days:30}]) {
    const metrics={...period,screening:{mode}};
    const rolling=Boolean(period.hours),weekly=period.days===7;
    const actions=!isBreakdown(mode);
    const report={
      active:[{fiveViews:3}],hasPulse:rolling,recent:rolling,weekly,peak:true,compare:true,
      outsideLabel:rolling?"Outside busiest 5 min":"Outside busiest day",
      hasInputs:actions,hasActions:actions,hasActionIps:actions&&(rolling||weekly),
      hasReview:mode==="opens"&&(rolling||weekly)
    };
    const {columns,sorts}=trafficFields(report,metrics);
    const help=rankingHelp(metrics,report);
    for(const key of columns)assert.ok(help.fields[key]?.length,key);
    for(const [key] of sorts)assert.ok(help.sorts[key]?.length,key);
    assert.ok(help.sorts.views.includes(filterHelp.get(mode)));
    assert.match(help.sorts.outsidePeak,rolling?/five consecutive minutes/:/UTC day/);
    assert.match(help.fields.Change,rolling?/second half/:/Yesterday/);
    if(report.hasReview) {
      assert.match(help.fields["Outside suspicious bursts"],/seven UTC dates/);
      assert.match(help.sorts.keptActionIps,/action outside suspicious minutes/);
    }
  }
});

test("a total IP sort compares like units outside bursts in both reports",()=>{
  const example={kept:3,keptIps:2,keptActionIps:2};
  assert.deepEqual(burstLabels(example,"actionIps"),["≈2 action IPs","3 opens","≈2 IPs"]);
  for(const key of ["estimate","viewIps"])
    assert.deepEqual(burstLabels(example,key),["≈2 IPs","3 opens","≈2 action IPs"]);
  assert.equal(burstLabels({...example,keptActionIps:null},"actionIps")[0],"— action IPs");
  const hints=rankingHelp({hours:8,screening:{mode:"opens"}},{});
  assert.match(hints.fields["IPs with a meaningful action"],/including suspicious minutes/);
  assert.match(hints.fields["Outside suspicious bursts"],/time of the action/);
  assert.match(hints.fields["IPs with a meaningful action"],/filter.*search.*download.*Tab alone.*time of the action/);
});

test("Data Drawer defines every rank, including independent traffic filters and network checks",async()=>{
  const {evidenceHelp}=await import("../admin/drawer-traffic.mjs");
  for(const mode of filters.keys()){
    const hints=evidenceHelp({mode,hours:48});
    for(const name of ["opens","actionIps","actionSignals","viewIps","kept","keptIps","keptActionIps",
      "activeDays","outsidePeak","interactions","recorded","clear","flagged","reloads",
      "activeMinutes","minutePeak","fiveViews","outsideFive","claims","match"])assert.ok(hints[name],name);
    assert.equal(hints.opens,filterHelp.get("opens"));
    assert.equal(hints.recorded,filterHelp.get("all"));
  }
});
