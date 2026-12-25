import test from 'node:test';
import assert from 'node:assert/strict';
import {incidentCsv,incidentGroups,incidentMinutes} from '../admin/incident-archive.mjs';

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
