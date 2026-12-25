import test from 'node:test';
import assert from 'node:assert/strict';
import {trafficEvidence,popularityRows,evidenceCsv} from '../admin/drawer-traffic.mjs';

const listing=(id,title)=>({id,title,access:'browser'});
const catalog=[listing('sky','Night sky'),listing('data','Data trail'),listing('old','Historic reports'),
  {id:'install',access:'install',title:'Private installations'}];
const tool=(tool,recorded,screened,flagged,known,opens,reloads,interactions,activeDays)=>
  ({tool,recorded,screened,flagged,known,opens,reloads,interactions,activeDays});
const claim=(tool,family,status,views,days)=>({tool,family,status,views,days});
const report={
  from:'2026-12-21',through:'2026-12-27',days:7,crawlerToolsBegan:'2026-12-24T22:58:00.000Z',
  interactionsBegan:'2026-12-24T23:05:00.000Z',crawlerChecksBegan:'2026-12-25T01:04:00.000Z',
  toolEvidence:[tool('sky',26,18,11,15,6,1,4,1),tool('data',4,4,1,4,3,0,2,3),
    tool('old',45,0,0,0,0,0,0,0),tool('retired',88,80,70,40,2,0,1,1),tool('site',998,0,0,0,0,0,0,0)],
  crawlerTools:[claim('sky','OAI-SearchBot','match',3,2),claim('sky','OAI-SearchBot','outside',1,1),
    claim('sky','Googlebot','unchecked',4,1),claim('data','Googlebot','unavailable',1,1),
    claim('retired','Other crawler','unsupported',2,1)],
};
test('tool popularity keeps raw, flagged, opens, first interactions and crawler checks independent',()=>{
  const model=trafficEvidence(report,catalog);
  assert.equal(model.measured,true);
  assert.deepEqual(model.families,['Googlebot','OAI-SearchBot']);
  const rows=popularityRows(model);
  assert.deepEqual(rows.map(r=>r.tool),['sky','data','old']);
  const [a,b]=rows;
  assert.deepEqual([a.recorded,a.opens,a.interactions,a.flagged,a.claims,a.checked,a.match],[26,6,4,11,8,4,3]);
  assert.deepEqual([b.claims,b.checked,b.match],[1,0,0]);
  assert.equal(popularityRows(model,'recorded')[0].tool,'old');
  assert.equal(popularityRows(model,'activeDays')[0].tool,'data');
  assert.deepEqual(popularityRows(model,'reloads').map(t=>[t.tool,t.known?t.reloads:null]),
    [['sky',1],['data',0],['old',null]]);
  assert.deepEqual(popularityRows(model,'claims','Googlebot','TRAIL').map(r=>r.tool),['data']);
  const [selected]=popularityRows(model,'claims','Googlebot');
  assert.deepEqual([selected.tool,selected.claims,selected.checked,selected.opens],['sky',4,0,6]);
  assert.equal(popularityRows(model,'claims','OAI-SearchBot').length,1);
  assert.equal(popularityRows(model,'claims','Googlebot','retired').length,0);
});
test('overlapping date counts remain separate and the CSV excludes identifiers, raw labels and spreadsheet formulas',()=>{
  const list=[...catalog,listing('sky','  =1+2')];
  const raw=structuredClone(report);
  raw.crawlerTools[0].internal='do-not-keep';
  raw.toolEvidence[0].token='do-not-keep';
  const model=trafficEvidence(raw,list);
  assert.doesNotMatch(JSON.stringify(model),/do-not-keep|retired/);
  const rows=popularityRows(model,'claims','OAI-SearchBot');
  const all=evidenceCsv(model,rows,'OAI-SearchBot'),details=evidenceCsv(model,rows,'OAI-SearchBot',true);
  assert.equal(all.trim().split('\r\n').length,2);
  assert.equal(details.trim().split('\r\n').length,3);
  assert.match(details,/"On list",3,2,/);
  assert.match(details,/"Outside list",1,1,/);
  assert.match(details,/"'  =1\+2"/);
  assert.doesNotMatch(all+details,/do-not-keep|Googlebot/);
  assert.match(all,/,26,18,11,15,6,1,4,1,"OAI-SearchBot",4,4,3,/);
});
test('unflagged views include unflagged refreshes and unknown navigation, never unscreened history',()=>{
  const model=trafficEvidence({...report,crawlerTools:[],toolEvidence:[
    tool('sky',10,7,2,4,1,2,0,1),
    tool('data',8,8,8,0,0,0,0,0),
    tool('old',45,0,0,0,0,0,0,0)
  ]},catalog);
  const rows=popularityRows(model,'clear');
  assert.deepEqual(rows.map(t=>[t.tool,t.clear]),[['sky',5],['data',0],['old',null]]);
  const cells=evidenceCsv(model,rows).trim().split('\r\n').map(row=>row.split(',').at(-1));
  assert.deepEqual(cells,['"Unflagged views"','5','0','""']);
  assert.doesNotMatch(evidenceCsv(model,rows,'',true),/Unflagged views/);
});
test('partial or contradictory evidence never silently becomes measured zero',()=>{
  assert.equal(trafficEvidence({},catalog),null);
  assert.equal(trafficEvidence({...report,toolEvidence:[tool('sky',1,2,1,1,0,0,0,0)]},catalog),null);
  assert.equal(trafficEvidence({...report,toolEvidence:[tool('sky',8,8,0,8,1,0,1,2)]},catalog),null);
  assert.equal(trafficEvidence({...report,toolEvidence:[...report.toolEvidence,report.toolEvidence[0]]},catalog),null);
  for(const crawlerTools of [undefined,[...report.crawlerTools,report.crawlerTools[0]],
    [claim('sky','Private-Name','match',1,1)],[claim('data','Googlebot','match',1,2)],
    [claim('data','Googlebot','match',3,1)],[claim('sky','Googlebot','invalid',2,1)]]) {
    const model=trafficEvidence({...report,crawlerTools},catalog);
    assert.equal(model.measured,false);
    assert.equal(model.families.length,0);
    assert.equal(popularityRows(model)[0].opens,6);
    assert.doesNotMatch(JSON.stringify(model),/Private-Name/);
  }
  const empty=trafficEvidence({...report,crawlerTools:[]},catalog);
  assert.ok(empty.measured);
  assert.equal(popularityRows(empty)[0].claims,0);
});

test('privacy-excluded browser tools have headline counts and blank diagnostics',()=>{
  const model=trafficEvidence({...report,toolEvidence:[tool('noticeguide',5,5,1,5,4,0,0,1)],
    crawlerTools:[]},[listing('noticeguide','Notice guide')]);
  const rows=popularityRows(model);
  assert.equal(rows.length,1);
  assert.match(evidenceCsv(model,rows),/,5,5,1,5,4,0,"",1,"All names","","","",/);
});

test('opens outside the busiest UTC date remove one tied peak and put missing coverage after measured zeros',()=>{
  const model=trafficEvidence({...report,toolEvidence:[
    {...report.toolEvidence[0],busiestDay:6},
    {...report.toolEvidence[1],busiestDay:1}, // one open on each of three tied dates
    tool('old',20,20,0,20,20,0,5,5)
  ]},catalog);
  assert.equal(model.hasPeak,true);
  const rows=popularityRows(model,'outsidePeak');
  assert.deepEqual(rows.map(t=>[t.tool,t.outsidePeak]),[['data',2],['sky',0],['old',null]]);
  const cells=evidenceCsv(model,rows).trim().split('\r\n').map(row=>row.split(',').at(-2));
  assert.deepEqual(cells,['"Opens outside busiest day"','2','0','""']);
});

test('old, single-day, rolling or impossible peak counts leave the comparison unknown',()=>{
  const withPeak=busiestDay=>({...report,toolEvidence:[{...report.toolEvidence[0],busiestDay}]});
  for(const packet of [report,{...withPeak(6),days:1,from:report.through},{...withPeak(6),hours:12},
    withPeak(-1),withPeak(7),withPeak(null),withPeak(1)]) {
    const model=trafficEvidence(packet,catalog);
    assert.equal(model.hasPeak,false);
    assert.equal(popularityRows(model)[0].outsidePeak,null);
  }
});
