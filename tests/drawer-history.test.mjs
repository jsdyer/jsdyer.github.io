import test from 'node:test';
import assert from 'node:assert/strict';
import {loadHistory,historyModel} from '../admin/drawer-history.mjs';

const day='2026-05-04';
function sample() {
  const totals={measured:2,expected:2,files:6,code:28,tests:7,markup:2,styles:4,source:15,
    commits:14,bot:6,merges:1,tools:102,blank:5,comment:1,pageviews:345};
  return {schema:1,observed:day+'T06:00:00Z',totals,
    calendar:{'2026-05-01':{commits:5,bot:1,active:2,merges:1},
      '2026-05-03':{commits:1,bot:0,active:1,merges:0},[day]:{commits:8,bot:5,active:1,merges:0}},
    catalogue:{'2026-05-01':{tools:93},'2026-05-03':{tools:104},[day]:{tools:102}},
    languages:{Python:22,HTML:2,CSS:4},snapshots:{[day]:{...totals}}};
}
const chart=(data,id,days=30)=>historyModel(data,days).charts.find(c=>c.id===id);
const values=c=>c.rows.map(r=>r.value);

test('Catalogue carries forward only between known revisions and counts removals',()=>{
  const data=sample();
  const g=chart(data,'growth');
  assert.deepEqual(values(g),[93,93,104,102]);
  assert.deepEqual(g.milestones,[{target:100,index:2}]);
  assert.deepEqual(values(g.choices[0]),[0,11,-2]);
  data.catalogue['2026-05-02']={tools:null};
  assert.deepEqual(values(chart(data,'growth')),[104,102]);
});
test('Commit averages and peaks include quiet days but never the unfinished day',()=>{
  const data=sample();
  const c=chart(data,'commits');
  assert.deepEqual(values(c),[5,0,1,8]);
  assert.match(c.insight,/2 per day across 3 completed/);
  assert.match(c.insight,/Peak of 5/);
  assert.match(c.insight,/16.7%/);
  assert.deepEqual(values(c.choices[0]),[4,0,1,3]);
  assert.deepEqual(values(c.choices[1]),[1,0,0,5]);
  assert.deepEqual(values(chart(data,'active')),[2,0,1,1]);
  data.calendar['2025-01-01']={commits:1,bot:0,merges:0,active:1};
  data.totals.commits++;
  assert.equal(chart(data,'commits',7).rows.length,8);
  assert.equal(chart(data,'commits',0).rows[0].label,'2025-01-01');
});
test('Snapshots retain actual measurements only, including optional counters',()=>{
  const data=sample();
  assert.deepEqual(values(chart(data,'reading-code')),[28]);
  data.snapshots['2026-05-01']={measured:1,expected:1,code:14};
  const s=chart(data,'reading-code');
  assert.deepEqual(values(s),[14,28]);
  assert.deepEqual(values(s.choices.find(c=>c.id==='reading-pageviews')),[345]);
  assert.equal(historyModel(data,30,Date.parse(data.observed)).notice,'');
  assert.match(historyModel(data,30,Date.parse('2026-05-09')).notice,/two days/);
  assert.deepEqual(values(chart(data,'parts')),[15,7,4,2]);
});
test('Inconsistent or partial results never display as complete history',()=>{
  for (const change of [d=>d.totals.measured--,d=>d.totals.code++,d=>d.totals.bot++,
    d=>d.snapshots[day].measured--,d=>d.languages.CSS--,d=>d.catalogue[day].tools--,
    d=>d.calendar[day].active=3,d=>d.catalogue['2026-04-31']={tools:100},d=>d.schema++]) {
    const data=sample();
    change(data);
    assert.throws(()=>historyModel(data),/reconcile|Incomplete scan/);
  }
});
test('Direct access is pinned, uncached, revocable and does not retain a private URL from input',async()=>{
  const session={signal:new AbortController().signal,token:'example'};
  const controller=new AbortController();
  let used;
  const data=await loadHistory(session,controller.signal,(url,init)=>{
    assert.equal(url,'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/drawer-history.json?ref=main');
    assert.equal(init.credentials,'omit');
    assert.equal(init.cache,'no-store');
    assert.equal(init.redirect,'error');
    assert.equal(init.referrerPolicy,'no-referrer');
    assert.equal(init.headers.Authorization,'Bearer example');
    used=init.signal;
    return Response.json(sample());
  });
  assert.equal(data.totals.code,28);
  controller.abort();
  assert.equal(used.aborted,true);
  for (const status of [401,403,404,503]) {
    await assert.rejects(loadHistory(session,session.signal,()=>new Response(null,{status})),e=>
      status===401 ? e.status===401 : status===503 ? /refreshing/.test(e.message) : !e.status && /Contents read/.test(e.message));
  }
});

test('missing and retained counter readings are distinguishable from current evidence',()=>{
  const x=sample();
  x.siteCounters={missing:['feed','pageviews'],observed:{pageviews:day+'T02:00:00Z'}};
  const {notice}=historyModel(x,7,Date.parse(x.observed));
  assert.match(notice,/Feed cards unavailable/);
  assert.match(notice,/Lifetime views last read at 02:00 UTC/);
  x.siteCounters.observed.pageviews='2026-05-03T02:00:00Z';
  assert.throws(()=>historyModel(x));
});
