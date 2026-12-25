import test from 'node:test';
import assert from 'node:assert/strict';
import {incidentInteractions,incidentChecks,incidentCsv,incidentGroups,incidentMinutes} from '../admin/incident-archive.mjs';

const t = Date.parse('2026-11-18T23:59Z')/60000;
const count = (label,views)=>({label,views});
const item={id:'id1',tool:'example',first:t,last:t+2,views:12,screened:9,flagged:7,peak:12,estimate:2,unusual:1};
const row={minute:t,views:9,screened:9,flagged:7,estimate:2,allTools:21,
  signals:{measured:21,checked:0,verified:0,declared:18,automated:1},
  agents:[count('Googlebot/2',7),count('Safari/19',2)],browsers:[count('Safari',2)],
  reasons:[count('Googlebot',7),count('clear',2)],networks:[count('AS852',7),count('Unknown',2)],
  navigation:[count('navigate',9)],tools:[],errors:[count('Rate limited',1)]};
const last={...row,minute:t+2,views:3,screened:0,flagged:0,estimate:null,agents:[],browsers:[],reasons:[],
  networks:[],navigation:[],errors:[]};

test('incident timeline restores quiet minutes without inferring reach, flags or names from site totals',()=>{
  const rows=incidentMinutes({item,minutes:[last,row]});
  assert.deepEqual(rows.map(r=>r.minute),[t,t+1,t+2]);
  assert.deepEqual(rows.map(r=>r.views),[9,0,3]);
  assert.deepEqual(rows.map(r=>r.estimate),[2,null,null]);
  assert.equal(rows[2].screened,0);
  assert.equal(rows[2].signals.declared,18);
  assert.deepEqual(incidentGroups(rows,'agents'),[count('Googlebot/2',7),count('Safari/19',2)]);
  assert.deepEqual(incidentGroups([rows[2]],'agents'),[]);
  assert.deepEqual(incidentGroups([row,row],'networks'),[count('AS852',14),count('Unknown',4)]);
});

test('network checks stay with the incident and minute, and grouped results have no inferred outcome',()=>{
  const checks=[count('Googlebot · match',4),count('OAI-SearchBot · outside',2),count('Others combined',1)];
  const rows=incidentMinutes({item,minutes:[{...row,checks},last]});
  assert.deepEqual(rows.map(r=>r.checks),[checks,[],[]]);
  assert.deepEqual(incidentGroups([last],'checks'),[]);
  const report=incidentChecks(incidentGroups(rows,'checks'));
  assert.deepEqual([report.reported,report.pooled,report.matched,report.compared],[6,1,4,6]);
  assert.equal(report.rows[0].family,'Googlebot');
  const csv=incidentCsv(item,rows);
  assert.match(csv,/Crawler network checks/);
  assert.match(csv,/Googlebot · match \(4\) \| OAI-SearchBot · outside \(2\) \| Others combined \(1\)/);
  for(const bad of [null,[null],[count('Unknown name · match',1)],[count('Googlebot · verified',1)],
    [count('Googlebot · match',10)],[checks[0],checks[0]],[checks[2],checks[2]]]){
    assert.equal(incidentMinutes({item,minutes:[{...row,checks:bad},last]}),null);
  }
});

test('mismatched, invalid or overlapping minute records are unavailable',()=>{
  for(const bad of [{minute:t+3},{minute:t+2},{minute:t-1},{screened:10},{flagged:10},{agents:null},
    {errors:[]},{allTools:-1},{signals:{measured:21}},{networks:[count('AS852',-1)]}]) {
    assert.equal(incidentMinutes({item,minutes:[{...row,...bad},last]}),null);
  }
  for(const bad of [{views:99},{unusual:3},{flagged:8},{screened:10},{last:t+60},{id:null}]){
    assert.equal(incidentMinutes({item:{...item,...bad},minutes:[row,last]}),null);
  }
});

test('request-only records keep error counts separate from views',()=>{
  const requests=[count('Rate limited',14)];
  const minute={...last,views:0,errors:requests};
  const result=incidentMinutes({item:{...item,first:last.minute,tool:'!',views:0,peak:14,screened:0,
    flagged:0,estimate:null,unusual:14},minutes:[minute]});
  assert.deepEqual(incidentGroups(result,'errors'),requests);
  assert.equal(result[0].views,0);
});

test('CSV crosses midnight, never serializes extra properties and protects spreadsheet text',()=>{
  const rows=incidentMinutes({item,minutes:[row,last]});
  const csv=incidentCsv({...item,internal:'DO_NOT_EXPORT'},rows.map(r=>({...r,token:'DO_NOT_EXPORT'})));
  assert.match(csv,/2026-11-18 23:59",9,9,7,2,21/);
  assert.match(csv,/2026-11-19 00:01",3,0,"","",21/);
  assert.match(csv,/Googlebot\/2 \(7\)/);
  assert.doesNotMatch(csv,/DO_NOT_EXPORT/);
  assert.equal(csv.trim().split('\r\n').length,4);
  const hostile=incidentCsv(item,[{...row,agents:[count('=1+2',1)]}]);
  assert.match(hostile,/"'=1\+2 \(1\)"/);
});

test('first interactions use press time, preserve measured zero and leave missing minutes unmeasured',()=>{
  const minutes=[{...row,interactions:0},{...last,interactions:5}];
  const rows=incidentMinutes({item,minutes});
  assert.deepEqual(rows.map(r=>r.interactions),[0,undefined,5]);
  const summary=incidentInteractions(item,rows);
  assert.match(summary,/5 first interactions on this tool/);
  assert.match(summary,/cover 2 of 3 minutes/);
  assert.match(summary,/different minutes/);
  assert.match(summary,/start of a swipe/);
  assert.match(summary,/equal totals cannot prove every open led to a press/);
  assert.match(incidentInteractions({...item,tool:'*'},rows),/across eligible tools/);
  for(const tool of ['site','!'])assert.equal(incidentInteractions({...item,tool},rows),null);
  assert.match(incidentInteractions(item,[rows[0]]),/^0 first interactions/);
  const csv=incidentCsv(item,rows).trim().split('\r\n');
  assert.deepEqual(csv.map(line=>line.split(',').at(-1)),['"First interactions"','0','""','5']);
  const older=incidentMinutes({item,minutes:[row,{...last,interactions:null}]});
  assert.equal(incidentInteractions(item,older),null);
  assert.ok(incidentCsv(item,older).trim().split('\r\n').slice(1).every(line=>line.endsWith(',""')));
  for(const interactions of [-1,1.2,false,'1',{},Infinity,Number.MAX_SAFE_INTEGER+1]){
    assert.equal(incidentMinutes({item,minutes:[{...row,interactions},last]}),null);
  }
  assert.equal(incidentMinutes({item,minutes:[{...row,interactions:Number.MAX_SAFE_INTEGER},minutes[1]]}),null);
});
