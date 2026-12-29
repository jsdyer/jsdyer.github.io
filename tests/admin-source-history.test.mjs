import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {latestReceiver, receivers, sourceHistory, watchdogActor} from '../admin/source-history.mjs';

const repo='carecompass';
const run={id:1234, status:'completed', conclusion:'success', event:'workflow_dispatch',
  actor:{login:watchdogActor},head_branch:'main',path:'.github/workflows/vps-recovery.yml',
  repository:{full_name:'jsdyer/'+repo},created_at:'2026-12-23T12:34:56Z'};
const summary=patch=>latestReceiver(repo,{total_count:5,workflow_runs:[{...run,...patch}]});
const empty={total_count:0,workflow_runs:[]};

test('receiver allowlist follows the reviewed adapters',()=>{
  const manifest=JSON.parse(readFileSync(new URL('../services/source-recovery/manifest.json',import.meta.url)));
  assert.deepEqual(receivers,Object.keys(manifest).sort());
});

test('latest dispatch uses only the matching receiver metadata and rebuilds its link',()=>{
  assert.equal(latestReceiver(repo,empty).state,'quiet');
  assert.deepEqual(summary({html_url:'https://example.org/',inputs:{receipt:'unused'},display_title:'untrusted'}),
    {repo,state:'passed',label:'Succeeded',when:'2026-12-23 12:34 UTC',url:'https://github.com/jsdyer/carecompass/actions/runs/1234'});
  for(const conclusion of ['failure','timed_out','action_required']) assert.equal(summary({conclusion}).state,'failed');
  for(const conclusion of ['skipped','cancelled']) assert.equal(summary({conclusion}).state,'other');
  for(const status of ['queued','in_progress','waiting']) assert.equal(summary({status,conclusion:null}).state,'active');
  for(const patch of [{actor:{login:'other'}},{event:'push'},{head_branch:'test'},{id:0},{path:'wrong'},
    {status:'unknown'},{conclusion:'unknown'},{repository:{full_name:'other/'+repo}},{created_at:'invalid'}]){
    assert.throws(()=>summary(patch));
  }
  for(const data of [null,{}, {...empty,total_count:2}, {...empty,workflow_runs:[run]}]) {
    assert.throws(()=>latestReceiver(repo,data));
  }
});

test('bounded unauthenticated requests distinguish unavailable receivers from a quiet history',async()=>{
  const calls=[];
  let inflight=0,peak=0;
  const rows=await sourceHistory(new AbortController().signal,async(url,options)=>{
    const u=new URL(url);
    calls.push({u,options});
    peak=Math.max(peak,++inflight);
    await new Promise(resolve=>setTimeout(resolve,1));
    inflight--;
    if(u.pathname.includes('bikecounts')) return new Response(null,{status:429});
    if(u.pathname.includes('recallradar')) return new Response(null,{status:404});
    if(u.pathname.includes('carecompass')) return Response.json({total_count:1,workflow_runs:[run]});
    if(u.pathname.includes('schoolcompass')) return Response.json({});
    return Response.json(empty);
  });
  assert.equal(peak,3);
  assert.deepEqual(rows.map(r=>r.repo),receivers);
  assert.equal(rows.filter(r=>r.state==='unavailable').length,3);
  assert.equal(rows.filter(r=>r.state==='quiet').length,receivers.length-4);
  assert.equal(rows.find(r=>r.repo===repo).state,'passed');
  assert.equal(calls.length,receivers.length);
  for (const {u,options} of calls) {
    assert.equal(u.origin,'https://api.github.com');
    assert.match(u.pathname,/^\/repos\/jsdyer\/[a-z]+\/actions\/workflows\/vps-recovery\.yml\/runs$/);
    assert.deepEqual(Object.fromEntries(u.searchParams),{event:'workflow_dispatch',actor:watchdogActor,branch:'main',per_page:'1'});
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.equal(options.redirect,'error');
    assert.equal(options.headers,undefined);
  }
});

test('locking or changing history stops the remaining requests',async()=>{
  const controller=new AbortController();
  let requests=0;
  await assert.rejects(sourceHistory(controller.signal,async()=>{
    requests++;
    controller.abort();
    return Response.json(empty);
  }),{name:'AbortError'});
  assert.equal(requests,1);
});

import {verifyPass, sourcePasses, passOrder} from '../admin/source-history.mjs';
const pass={...run,run_attempt:1,repository:{full_name:'jsdyer/jsdyer.github.io'},
  path:'.github/workflows/source-pass.yml',
  display_title:'Source pass v1 denied wait skip timeout sent review unavailable skip busy disabled limited'};

test('a source report is distinct from its receiver workflow',async()=>{
  assert.deepEqual(passOrder,receivers);
  const result=verifyPass(pass);
  assert.equal(result.states.abusepulse,'Source denied access');
  assert.equal(result.states.carecompass,'Submitted to GitHub');
  assert.equal(result.states.waitatlas,'Source rate limit');
  assert.deepEqual(result.attempted,['abusepulse','bikecounts','carecompass','documenttrail',
    'gamblingregulatorwatch','recallradar','schoolcompass','waitatlas']);
  assert.equal(result.sent,1);
  assert.equal(result.selected,9);
  assert.equal(result.waiting,1);
  for(const changes of [{actor:{}},{repository:{}},{path:run.path},{run_attempt:2},{status:'running'},
      {head_branch:'other'},{conclusion:'failure'},{display_title:pass.display_title+' skip'},
      {display_title:pass.display_title.replace('wait','constructor')}]){
    assert.throws(()=>verifyPass({...pass,...changes}));
  }
  const signal=new AbortController().signal;
  const rows=await sourcePasses(signal,async(url,opts)=>{
    assert.equal(opts.credentials,'omit');
    assert.equal(opts.headers,undefined);
    assert.equal(opts.redirect,'error');
    assert.match(url,/source-pass\.yml/);
    return Response.json({total_count:1,workflow_runs:[pass]});
  });
  assert.deepEqual(rows,[result]);
  assert.deepEqual(await sourcePasses(signal,async()=>Response.json(empty)),[]);
  assert.equal(await sourcePasses(signal,async()=>new Response(null,{status:429})),null);
});
