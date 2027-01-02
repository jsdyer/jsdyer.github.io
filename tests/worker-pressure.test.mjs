import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pressureModel, routeModel,target} from '../admin/worker-pressure.mjs';

const start = Date.UTC(2027,0,1), end = start + 3600000;
const report = {start, end,
  minutes:Array.from({length:60},(_,i)=>({account:7,visitor:6,singapore:i%2})),
  locations:[{code:'YVR',calls:330},{code:'SIN',calls:30}]};
const event = {route:'/event-backup',method:'POST',status:204,calls:22,singapore:11,sgSource:9,siteOrigin:18,repeats:4,pageviews:17};
const routes = {start,end,version:1,first:start+60000,rows:[event]};

test('pace includes every Worker. SIN is a subset of visitor API calls.', () => {
  const model = pressureModel(report);
  assert.deepEqual(model,{account:420,visitor:360,singapore:30,peak:59,pace:10080});
  assert.ok(model.pace > target);
  assert.ok(pressureModel({...report,minutes:report.minutes.map(m=>({...m,account:6}))}).pace < target);
});

test('an incomplete or inconsistent report stays unavailable', () => {
  for (const data of [null,{}, {...report,end:end-1}, {...report,minutes:report.minutes.slice(1)},
      {...report,locations:[{code:'SIN',calls:360}]},
      {...report,minutes:report.minutes.map(m=>({...m,singapore:7}))},
      {...report,minutes:report.minutes.map(m=>({...m,account:null}))}]) {
    assert.equal(pressureModel(data),null);
  }
});

test('route rows preserve preflights, HTTP rejections and duplicates as separate measures', () => {
  const opts = {...event,method:'OPTIONS',pageviews:0,repeats:0,calls:30};
  const error = {...event,status:403,pageviews:0,repeats:0};
  const expected = {rows:[opts,event,error],calls:74,options:30,errors:22};
  assert.deepEqual(routeModel({...routes,rows:[event,opts,error]},'1h'),expected);
  assert.deepEqual(routeModel({...routes,end:start+86400000,rows:[event,opts,error]},'24h'),expected);
  assert.deepEqual(routeModel({...routes,rows:[],first:null},'1h'),{rows:[]});
});

test('do not label missing route samples as a measured zero', () => {
  assert.equal(routeModel(routes,'24h'),null);
  for (const data of [null, {...routes,rows:[]},{...routes,rows:[event,event]}, {...routes,first:0},
      {...routes,first:null},{...routes,first:end}, {...routes,rows:[{...event,route:'/event?query'}]},
      {...routes,rows:[{...event,sgSource:null}]}, {...routes,rows:[{...event,singapore:23}]}]) {
    assert.equal(routeModel(data,'1h'),null);
  }
});

test('optional older route evidence exposes approved labels only',()=>{
  const legacy=[{kind:'preflight',format:'content-type',calls:12,sgSource:7,singapore:10}];
  const sample={...routes,rows:[event],legacy};
  assert.equal(routeModel(sample,'1h').legacy[0].label,'OPTIONS · content type');
  for(const bad of [{kind:'user content'},{format:'user header'},{calls:2}]){
    assert.equal(routeModel({...sample,legacy:[{...legacy[0],...bad}]},'1h').legacy,undefined);
  }
});

const claim = {host:'api',method:'HEAD',target:'settings',status:404,network:'match',calls:8};
test('Claude-User counts are window totals with separate network results and no request data',()=>{
  const claims = [{...claim,raw:'private'},
    {...claim,host:'original',method:'GET',target:'robots',status:200,network:'outside',calls:5},
    {...claim,host:'other',method:'OTHER',target:'other',network:'unavailable',calls:2},
    {...claim,method:'GET',status:403,calls:1}];
  const expected = {calls:16,missing:10,settingsHead:8,network:{match:9,outside:5,unavailable:2},
    host:{api:9,original:5,other:2},method:{HEAD:8,GET:6,OTHER:2},target:{settings:9,robots:5,other:2}};
  assert.deepEqual(routeModel({...routes,claims},'1h').claims,expected);
  assert.deepEqual(routeModel({...routes,end:start+86400000,claims},'24h').claims,expected);
  const unchecked = routeModel({...routes,claims:[{...claim,network:'unavailable'}]},'1h');
  assert.deepEqual(unchecked.claims.network,{match:0,outside:0,unavailable:8});
});

test('missing or invalid Claude-User rows leave the original route report intact',()=>{
  const expected = routeModel(routes,'1h');
  for (const claims of [undefined,null,{},[],[null],[claim,claim],[claim,{...claim,status:503,calls:15}]]) {
    assert.deepEqual(routeModel({...routes,claims},'1h'),expected);
  }
  for (const invalid of [{host:'untrusted'},{method:'POST'},{target:'/private'},{network:'__proto__'},
    {target:['settings']},{calls:0},{calls:'3'},{calls:23},{status:99},{status:600},{status:'404'}]) {
    assert.deepEqual(routeModel({...routes,claims:[{...claim,...invalid}]},'1h'),expected);
  }
});

test('compare the same network check on different hosts and bot labels without keeping the request',()=>{
  const claims = [
    {...claim,bot:'Googlebot',calls:2,network:'outside',raw:'/private',address:'private'},
    {...claim,bot:'Googlebot',calls:3,method:'GET',network:'outside'},
    {...claim,bot:'Googlebot',calls:4,network:'unavailable'},
    {...claim,bot:'Googlebot',calls:1,host:'original'},
    {...claim,bot:'Claude-User',calls:3,network:'outside'},
    {...claim,calls:6},
    {...claim,bot:'Bingbot',host:'other',calls:2,network:'unavailable'}
  ];
  const model = routeModel({...routes,claims},'1h');
  assert.deepEqual(model.claims.network,{match:7,outside:8,unavailable:6});
  assert.deepEqual(model.claims.host,{api:18,original:1,other:2});
  assert.deepEqual(model.claimGroups,[
    {bot:'Googlebot',host:'api',match:0,outside:5,unavailable:4},
    {bot:'Claude-User',host:'api',match:6,outside:3,unavailable:0},
    {bot:'Googlebot',host:'original',match:1,outside:0,unavailable:0},
    {bot:'Bingbot',host:'other',match:0,outside:0,unavailable:2}
  ]);
  assert.equal(model.claims.calls,21);
  assert.doesNotMatch(JSON.stringify(model),/private/);
  assert.deepEqual(routeModel({...routes,claims:[...claims].reverse()},'1h'),model);
});

test('old snapshots mean Claude-User only when the bot property is absent',()=>{
  const before = routeModel({...routes,claims:[claim]},'1h');
  const after = routeModel({...routes,claims:[{...claim,bot:'Claude-User'}]},'1h');
  assert.deepEqual(before,after);
  assert.equal(before.claimGroups[0].bot,'Claude-User');
  const plain = routeModel(routes,'1h');
  for (const bot of [undefined,null,'',false,['Googlebot'],'Googlebot/2.1','__proto__','constructor','Other Google']) {
    assert.deepEqual(routeModel({...routes,claims:[claim,{...claim,bot}]},'1h'),plain);
  }
  assert.deepEqual(routeModel({...routes,claims:[claim,{...claim,bot:'Claude-User'}]},'1h'),plain);
});

test('all supported Worker products stay separate even when sharing a published list',async()=>{
  const src = readFileSync(new URL('../services/cloudflare-visitor/crawler-networks.js',import.meta.url),'utf8');
  const {workerClaimSources} = await import('data:text/javascript;base64,'+
    Buffer.from(src+'\nexport {workerClaimSources};').toString('base64'));
  const claims = [...workerClaimSources.keys()].map(bot=>({...claim,bot,calls:1}));
  const sample = routeModel({...routes,claims,rows:[{...event,calls:claims.length}]},'1h');
  assert.equal(sample.claimGroups.length,claims.length);
  assert.equal(sample.claims.network.match,claims.length);
  assert.equal(sample.claims.settingsHead,claims.length);
});

test('a capped list of Worker checks remains visibly partial even when routes fit',()=>{
  const claims = Array.from({length:513},(_,i)=>({...claim,bot:'CCBot',calls:1,
    method:i<500?'GET':'HEAD',status:100+i%500}));
  const data = {...routes,rows:[{...event,calls:513}]};
  assert.equal(routeModel({...data,claims:claims.slice(0,511)},'1h').claimsAtLimit,false);
  assert.equal(routeModel({...data,claims:claims.slice(0,512)},'1h').claimsAtLimit,true);
  assert.deepEqual(routeModel({...data,claims},'1h'),routeModel(data,'1h'));
});
