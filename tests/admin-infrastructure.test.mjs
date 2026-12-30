import test from 'node:test';
import assert from 'node:assert/strict';
import {hourlyModel,usageEfficiency} from '../admin/infrastructure.mjs';
import {journalModel, mergeRefreshes, matchingRefreshes} from '../admin/refresh-journal.mjs';

const iso = hours=>new Date(Date.UTC(2026,11,22) + 3600000 * hours).toISOString();
function fixture() {
  const worker = {requests:101,subrequests:17,outcomes:[{status:'success',requests:100},{status:'clientDisconnected',requests:1}]};
  const database = {readQueries:6,writeQueries:1,rowsRead:50,rowsWritten:2};
  const hourly = {worker:[],database:[]};
  for (let i=0;i<25;i++) {
    const times = {start:iso(Math.max(.25,i)),end:iso(Math.min(24.25,i+1))};
    hourly.worker.push({...times,...(i===0 ? worker : {requests:0,subrequests:0,outcomes:[]})});
    hourly.database.push({...times,...(i===24 ? database : {readQueries:0,writeQueries:0,rowsRead:0,rowsWritten:0})});
  }
  return {start:iso(.25),end:iso(24.25),worker,database,hourly};
}

test('both partial hours are distinct, measured zeros and Worker execution outcomes are selectable',()=>{
  const report = fixture();
  const {points,metrics} = hourlyModel(report,'worker');
  assert.deepEqual(metrics,['Worker requests','Outbound subrequests','success','clientDisconnected']);
  assert.equal(points.length,25);
  assert.equal(points[0].partial,true);
  assert.equal(points[24].partial,true);
  assert.match(points[0].label,/00:15:00 – 01:00:00 UTC/);
  assert.match(points[24].label,/00:00:00 – 00:15:00 UTC/);
  assert.deepEqual(points[0].values,[101,17,100,1]);
  assert.deepEqual(points[1].values,[0,0,0,0]);
  assert.equal(points[1].partial,false);
  assert.deepEqual(hourlyModel(report,'database').points[24].values,[6,1,50,2]);
});

test('reject a graph whose time boundaries or per-outcome sums disagree with the 24h totals',()=>{
  for (const mutate of [
    report=>delete report.hourly.worker,
    report=>report.hourly.worker.splice(10,1),
    report=>report.hourly.worker[2].end=iso(3.25),
    report=>report.hourly.worker[0].requests=99,
    report=>report.hourly.worker[0].outcomes[1].status='success',
    report=>report.hourly.worker[0].outcomes[1].requests=null,
    report=>report.worker.outcomes[0].requests++,
    report=>report.worker.subrequests++,
  ]) {
    const report = fixture();
    mutate(report);
    assert.equal(hourlyModel(report,'worker'),null);
    assert.ok(hourlyModel(report,'database'));
  }
  const fallback = fixture();
  delete fallback.hourly;
  assert.equal(hourlyModel(fallback,'database'),null);
  assert.equal(hourlyModel(fallback,'worker'),null);
});

test('rates weight all 24 hours, including partial hours, with no assumption of one subrequest per request',()=>{
  const report = fixture();
  Object.assign(report.hourly.worker[4],{requests:1,subrequests:187,outcomes:[{status:'success',requests:1}]});
  Object.assign(report.worker,{requests:102,subrequests:204});
  report.worker.outcomes[0].requests++;
  Object.assign(report.hourly.database[2],{readQueries:2,writeQueries:3,rowsRead:30,rowsWritten:3});
  Object.assign(report.hourly.database[3],{readQueries:1,rowsRead:28});
  Object.assign(report.database,{readQueries:9,writeQueries:4,rowsRead:108,rowsWritten:5});
  const {rates,peak}=usageEfficiency(report);
  assert.deepEqual(rates.map(([,n])=>n),[200,12,1.25]);
  // The largest row count (50) is partial. The largest ratio (28) is one query.
  assert.match(peak.label,/02:00:00 – 03:00:00 UTC/);
  assert.deepEqual([peak.readQueries,peak.rowsRead,peak.share,peak.perQuery,peak.overall],[2,30,30/108,15,12]);
  const {points}=hourlyModel(report,'database');
  assert.deepEqual(points[2].rates.map(([,n])=>n),[15,1]);
  assert.deepEqual(points[5].rates.map(([,n])=>n),[null,null]);
});

test('unavailable hourly breakdown leaves valid ratios intact, missing or zero denominators never invent rates',()=>{
  const report=fixture();
  assert.equal(usageEfficiency(report).peak,null);
  report.hourly.database[6].rowsRead=1;
  assert.equal(usageEfficiency(report).peak,null);
  delete report.hourly;
  report.worker.requests=0;
  report.worker.subrequests=0;
  report.worker.outcomes=[];
  report.database={readQueries:0,writeQueries:3,rowsRead:17,rowsWritten:0};
  assert.deepEqual(usageEfficiency(report).rates.map(([,n])=>n),[null,null,0]);
  report.worker.outcomes=[null];
  assert.equal(usageEfficiency(report).rates.length,2);
  report.database.writeQueries=-1;
  assert.equal(usageEfficiency(report),null);
  assert.equal(usageEfficiency({...fixture(),start:iso(1)}),null);
});

test('the latest full hour wins a tie, including rows read without a counted read query',()=>{
  const report=fixture();
  Object.assign(report.hourly.database[3],{readQueries:1,rowsRead:40});
  report.hourly.database[10].rowsRead=40;
  Object.assign(report.database,{readQueries:7,rowsRead:130});
  const {peak}=usageEfficiency(report);
  assert.match(peak.label,/10:00:00 – 11:00:00 UTC/);
  assert.equal(peak.perQuery,null);
  assert.equal(peak.share,40/130);
});

test('refresh points preserve workflow outcomes independently of recorded checks and respect selected scope',()=>{
  const reports = [
    {run_id:2,attempt:1,checked_at:iso(1),details:[{tool:'one',status:'recovered'}],
      counts:{changed:0,recovered:1,unavailable:0,unchanged:4}},
    {run_id:3,attempt:1,checked_at:iso(2),details:[{tool:'two',status:'changed'},{tool:'one',status:'unavailable'}],
      counts:{changed:1,recovered:0,unavailable:1,unchanged:6}, checked_by_tool:{one:3,two:5}},
  ];
  const entries = mergeRefreshes(reports,[
    {id:1,conclusion:'failure',created_at:iso(0)},
    {id:3,conclusion:'success',created_at:iso(2)},
    {id:4,status:'queued',created_at:iso(3)},
  ]);
  const {points} = journalModel(entries,'','');
  assert.deepEqual(points.map(p=>p.outcome),['!','?','✓','…']);
  assert.deepEqual(points[0].values,[null,null,null,null]);
  assert.deepEqual(points[2].values,[1,0,1,6]);
  assert.match(points[2].label,/Run 3 · Attempt 1 · Workflow success/);
  assert.equal(entries[0].id,'4');
  const tool = journalModel(matchingRefreshes(entries,'','one'),'one','');
  assert.deepEqual(tool.points.map(p=>p.values),[[0,1,0,null],[0,0,1,2]]);
  const flagged = journalModel(matchingRefreshes(entries,'attention','one'),'one','attention');
  assert.equal(flagged.metrics[flagged.initial],'Unavailable');
  assert.equal(flagged.points.length,1);
});

test('D1 write peak excludes partial hours but includes their rows in the 24-hour comparison',()=>{
  const report = fixture();
  assert.equal(usageEfficiency(report).writePeak,null);
  report.hourly.database[0].rowsWritten=100;
  report.hourly.database[2].rowsWritten=40;
  report.hourly.database[6].rowsWritten=40;
  report.database.rowsWritten=182;
  const {writePeak,peak}=usageEfficiency(report);
  assert.equal(peak,null);
  assert.match(writePeak.label,/06:00:00 – 07:00:00 UTC/);
  assert.equal(writePeak.rowsWritten,40);
  assert.equal(writePeak.remaining,142);
  assert.equal(writePeak.share,40/182);
  report.database.rowsWritten++;
  assert.equal(usageEfficiency(report).writePeak,null);
  delete report.hourly;
  assert.equal(usageEfficiency(report).writePeak,null);
});
