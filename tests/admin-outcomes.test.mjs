import test from 'node:test';
import assert from 'node:assert/strict';
import {outcomeSummary,validateReport,matchingOutcomes,reportAge,snapshotDescription,requestOutcomeCheck,includesFreshCheck,loadOutcomeReport} from '../admin/tool-outcomes.mjs';
const row={repo:'jsdyer/example',workflow:'refresh.yml',titles:['Example'],status:'attention',execution:{latest:{id:42,at:'2026-11-24T11:00:00Z',conclusion:'failure'}},output:{status:'recent',checks:[]},counts:[],reasons:[]};
const report={version:1,checked_at:'2026-11-24T12:00:00Z',rows:[row]};
test('older reports with a recorded refresh since the due time stay out of the late-only filter',()=>{
  const entry={...row,reasons:['No scheduled/manual run observed for the latest due time'],
    execution:{due_at:'2026-11-24T10:00:00Z',due_unobserved:true,latest_refresh:row.execution.latest}};
  assert.deepEqual(matchingOutcomes([entry],'late',''),[]);
  assert.deepEqual(matchingOutcomes([entry],'issues',''),[entry]);
  entry.execution.due_at='2026-11-24T12:00:00Z';
  assert.deepEqual(matchingOutcomes([entry],'late',''),[entry]);
});
test('workflow failure with current publication remains in attention filter',()=>{
  assert.equal(validateReport(report),report);
  assert.deepEqual(matchingOutcomes([row],'attention','Example'),[row]);
  assert.deepEqual(matchingOutcomes([row],'checked',''),[]);
});
test('report age cannot be confused with current tool health',()=>{
  assert.equal(reportAge(report,Date.parse('2026-11-24T13:00:00Z')),'recent');
  assert.equal(reportAge(report,Date.parse('2026-11-24T16:00:00Z')),'stale');
  assert.equal(reportAge(report,Date.parse('2026-11-24T11:00:00Z')),'future');
});
test('review filter includes uncertain data verification and excludes expected workflow-only checks',()=>{
  const limited={...row,status:'limited'};
  const check={...row,status:'workflow_only',output:{status:'not_configured',checks:[]}};
  assert.deepEqual(matchingOutcomes([row,limited,check],'review',''),[row,limited]);
  assert.deepEqual(matchingOutcomes([row,limited,check],'workflow_only',''),[check]);
  assert.equal(validateReport({...report,rows:[check]}).rows[0].status,'workflow_only');
});
test('malformed reports and duplicate workflows do not render as healthy',()=>{
  assert.throws(()=>validateReport({...report,rows:[row,row]}),/repeats/);
  assert.throws(()=>validateReport({...report,rows:[{...row,repo:'https://bad.example'}]}),/invalid/);
  assert.throws(()=>validateReport({...report,rows:[{...row,output:null}]}),/invalid/);
  assert.throws(()=>validateReport({...report,checked_at:'yesterday'}),/unsupported/);
});

test('saved-report wording and a pending request never claim live results',()=>{
  assert.match(snapshotDescription(report,Date.parse('2026-11-24T12:33:00Z')),/33 minutes old/);
  assert.match(snapshotDescription(report),/Later runs are not included/);
  assert.equal(includesFreshCheck(report,Date.parse(report.checked_at)),false);
  const fresh={...report,read_mode:'fresh',rows:[{...row,observed_at:'2026-11-24T12:01:00Z'}]};
  assert.equal(includesFreshCheck(fresh,Date.parse(report.checked_at)),true);
  assert.equal(includesFreshCheck(fresh,Date.parse('2026-11-24T12:02:00Z')),false);
});
test('explicit check dispatches only the fixed observer workflow with the existing session',async()=>{
  let call;
  const session={token:'test-token',signal:new AbortController().signal};
  const requested=await requestOutcomeCheck(session,async(url,options)=>{call={url,...options};return new Response(null,{status:204,headers:{Date:'Tue, 24 Nov 2026 12:01:00 GMT'}});});
  assert.equal(call.url,'https://api.github.com/repos/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml/dispatches');
  assert.equal(call.method,'POST');assert.deepEqual(JSON.parse(call.body),{ref:'main'});
  assert.equal(call.credentials,'omit');assert.equal(call.redirect,'error');
  assert.equal(call.headers.Authorization,'Bearer test-token');assert.equal(requested,Date.parse('2026-11-24T12:01:00Z'));
});
test('dispatch denial is actionable, does not pretend success, and 401 locks the session',async()=>{
  let locked=false;const session={token:'test-token',signal:new AbortController().signal,lock:()=>{locked=true;}};
  await assert.rejects(requestOutcomeCheck(session,async()=>new Response(null,{status:403})),/Actions to Read and write/);
  assert.equal(locked,false);
  await assert.rejects(requestOutcomeCheck(session,async()=>new Response(null,{status:401})),/expired/);
  assert.equal(locked,true);
  await assert.rejects(requestOutcomeCheck({signal:session.signal},async()=>{throw Error('must not fetch');}),/Sign in/);
});

test('current GitHub dispatch receipt is accepted but unexpected success content is not',async()=>{
  const session={token:'test-token',signal:new AbortController().signal};
  const request=async(url,options)=>{
    assert.equal(options.headers['X-GitHub-Api-Version'],'2026-03-10');
    return Response.json({workflow_run_id:123,html_url:'https://github.com/jsdyer/jsdyer.github.io/actions/runs/123'}, {headers:{Date:'Tue, 24 Nov 2026 17:00:00 GMT'}});
  };
  assert.equal(await requestOutcomeCheck(session,request),Date.parse('2026-11-24T17:00:00Z'));
  await assert.rejects(requestOutcomeCheck(session,async()=>Response.json({message:'unexpected'})),/unexpected dispatch response/);
});

test('report reads use the fixed GitHub API and show a newer failed Census run',async()=>{
  const census={...row,repo:'jsdyer/census-lens',titles:['Census Lens'],workflow:'pages.yml',execution:{latest:{id:45441466838,at:'2026-11-24T16:48:52Z',conclusion:'failure'}}};
  const current={...report,checked_at:'2026-11-24T17:06:24Z',rows:[census]};
  const signal=new AbortController().signal;
  const got=await loadOutcomeReport({token:'test-token'},signal,async(url,options)=>{
    const u=new URL(url);
    assert.equal(u.origin,'https://api.github.com');
    assert.equal(u.pathname,'/repos/jsdyer/jsdyer.github.io/contents/collector-outcomes.json');
    assert.equal(u.searchParams.get('ref'),'collector-outcomes-log');
    assert.ok(u.searchParams.get('check'));
    assert.equal(options.headers.Authorization,'Bearer test-token');
    assert.equal(options.headers.Accept,'application/vnd.github.raw+json');
    assert.equal(options.cache,'no-store');assert.equal(options.redirect,'error');assert.equal(options.credentials,'omit');
    assert.equal(options.signal,signal);
    return Response.json(current);
  });
  assert.deepEqual(matchingOutcomes(got.rows,'review','census'),[census]);
});

test('report read errors do not fall back to an old CDN report',async()=>{
  let calls=0,locked=false;
  const session={token:'test-token',lock:()=>{locked=true;}};
  await assert.rejects(loadOutcomeReport(session,new AbortController().signal,async()=>{calls++;return new Response(null,{status:403});}),/cached copy has not been substituted/);
  assert.equal(calls,1);assert.equal(locked,false);
  await assert.rejects(loadOutcomeReport(session,new AbortController().signal,async()=>new Response(null,{status:401})),/expired/);
  assert.equal(locked,true);
});

test('only a failed latest run counts as a GitHub failure, even in the review view',()=>{
  const rows=[row,{...row,execution:{latest:{conclusion:'success'}}},
    {...row,status:'limited',execution:{}},{...row,status:'running',execution:{latest:{conclusion:null}}},
    {...row,status:'checked',execution:{latest:{conclusion:'success'}}}];
  assert.deepEqual(matchingOutcomes(rows,'failed',''),[row]);
  assert.equal(matchingOutcomes(rows,'review','').length,3);
  assert.match(outcomeSummary(rows),/Latest GitHub run failed for 1 of 5 workflows/);
});

import {diagnosis,reviewCounts} from '../admin/tool-outcomes.mjs';
test('one primary group per workflow, with separate access to failed runs and search by cause',()=>{
  const source={...row,execution:{...row.execution,failed_jobs:[{id:3,reviewed:'Provider refused HTTP 403'}]}};
  const kept={...row,output:{...row.output,retained_areas:['Yukon']}};
  const late={...row,execution:{due_unobserved:true},reasons:['No scheduled/manual run observed for the latest due time']};
  const limited={...row,status:'limited'};
  const rows=[source,kept,late,limited,row];
  assert.deepEqual(reviewCounts(rows),{inspect:1,source:1,retained:1,proof:1,delay:1});
  assert.deepEqual(matchingOutcomes(rows,'review','403'),[source]);
  assert.deepEqual(matchingOutcomes(rows,'reason-retained','yukon'),[kept]);
  assert.equal(diagnosis({...source,status:'checked'}).kind,'');
});

test('reject malformed job evidence and surface named failed sources',()=>{
  const entry={...row,execution:{...row.execution,failed_jobs:[{id:101,http_codes:['503']}]},
    output:{...row.output,sources:[{name:'Archive',status:'failed',detail:'No readable rows'}]}};
  const data={...report,rows:[entry]};
  assert.match(diagnosis(validateReport(data).rows[0]).why,/Archive.*No readable rows/);
  entry.execution.failed_jobs[0].http_codes=['private text'];
  assert.throws(()=>validateReport(data),/job evidence/);
});

test('paused regulators can be found without counting a healthy collection as a failure',()=>{
  const entry={...row,status:'checked',execution:{},output:{...row.output,paused_sources:[{name:'Tobique'}]}};
  for(const q of ['Tobique','checks paused'])assert.deepEqual(matchingOutcomes([entry],'checked',q),[entry]);
  assert.deepEqual(matchingOutcomes([entry],'issues','Tobique'),[]);
});
