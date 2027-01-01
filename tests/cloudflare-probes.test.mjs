import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import {probeKind,advanceProbes,releaseProbes,checkedProbes} from '../services/cloudflare-edge/probes.mjs';
import {advance, DAY} from '../services/cloudflare-edge/history.mjs';
import {collect,pack,unpack,publicHistory} from '../services/cloudflare-edge/collector.mjs';
import {publicTrails} from '../services/cloudflare-edge/trails.mjs';

const day='2027-01-01', midnight=Date.parse(day), M=60000, S=5*M;
const row=(path,count,minute=0,status=404,sample=1,agent='private-agent')=>({
  count,dimensions:{clientRequestPath:path,userAgent:agent,edgeResponseStatus:status,
    datetimeMinute:new Date(midnight+minute*M).toISOString(),
    clientRequestHTTPMethodName:'GET',cacheStatus:'hit',clientCountryName:'CA'},
  sum:{edgeResponseBytes:count*5},avg:{sampleInterval:sample}});
const step=(previous,from,end,rows=[])=>advanceProbes(previous,midnight+from,midnight+end,rows,rows.map(()=>({})));
const panel=slots=>releaseProbes({version:1,sampled:false,slots:slots.map((rows,i)=>[i,rows])});

test('Munin labels are path-only, one per request, ignoring ordinary site endpoints',()=>{
  const examples={
    traversal:'/x/%2E%2E/y',jndi_log4j:'/x/ldap://',hnap:'/HNAP1',boaform:'/boaform/',
    camera_dvr:'/cgi-bin/luci/',phpunit:'/vendor/phpunit/',shell_probe:'/cmd.php',
    env_files:'/admin/.env',wp_login:'/wp-login.php',xmlrpc:'/xmlrpc.php',wordpress:'/wp-json/',
    phpmyadmin:'/phpmyadmin/',setup_php:'/install.php',sensitive_ext:'/backup.sql',
    backup_files:'/dump/',cgi_bin:'/cgi-bin/',admin_panels:'/manager/',api_probe:'/debug/',vendor:'/vendor/'
  };
  assert.equal(Object.keys(examples).length,19);
  for(const [kind,example] of Object.entries(examples))assert.equal(probeKind(example,404),kind);
  // Unexpected Java page names deserve their own category outside the Munin defaults.
  for(const path of ['/test.JSP','/test.jspX?secret=1','/admin/home.jsp'])assert.equal(probeKind(path,200),'java_pages');
  for(const path of ['/test.jsp.png','/page?.env','/page?name=/admin/','/page#/debug','/API/v1/tools.json',
    '/admin/','/admin/site.mjs','/tools/waystation/vendor/install.js','/vendor/asset.css','/x/old-invoice.html'])
    assert.equal(probeKind(path,200,'tool'),null,path);
  assert.equal(probeKind('/admin/unexpected',404),'admin_panels');
  assert.equal(probeKind('/vendor/asset.css',404,'tool'),'vendor');
  assert.equal(probeKind('/api/v1/settings.php',403),'env_files');
});

test('disjoint portions of one minute combine without repeating a request or releasing raw observations',()=>{
  const start=step(null,0,38000,[row('/x/.env?name=private',4,0,404,2)]);
  assert.equal(releaseProbes(start),undefined);
  const later=step(start,38000,S+M,[row('/config.php',7),row('/index.html',120,4),row('/admin/',20,5)]);
  assert.deepEqual(later.slots,[[0,[['env_files',11,11]]]]);
  assert.deepEqual(start.slots,[]);
  assert.deepEqual(releaseProbes(later),{version:1,sampled:true,coverage:[[0,1]],matches:11,missing:11,
    groups:[{kind:'env_files',matches:11,missing:11}],bins:[[0,11]]});
  assert.doesNotMatch(JSON.stringify(later),/index|config|\.env|private|\.php|\/admin/);
  assert.throws(()=>step(later,38000,S,[]));
  const last=step(later,S+M,2*S);
  assert.deepEqual(last.slots[1],[1,[['admin_panels',20,20]]]);
  assert.deepEqual(checkedProbes(releaseProbes(last)),releaseProbes(last));
});

test('mid-slot starts, timing errors and gaps cannot create measured zeroes',()=>{
  const launch=step(null,M,2*S,[row('/.env',999,1),row('/.env',1,5)]);
  assert.deepEqual(launch.slots,[[1,[['env_files',1,1]]]]);
  const part=step(launch,2*S,2*S+M,[row('/admin/',45,10)]);
  const bad=row('/page',5,11);
  delete bad.dimensions.datetimeMinute;
  assert.throws(()=>step(part,2*S+M,2*S+2*M,[bad]));
  assert.throws(()=>step(part,2*S+M,2*S+2*M,[row('/x',100,12)]));
  const after=step(part,2*S+2*M,4*S,[row('/vendor/',12,14)]);
  assert.deepEqual(after.slots[1],[3,[]]);
  const published=releaseProbes(after);
  assert.deepEqual(published.coverage,[[1,2],[3,4]]);
  assert.equal(published.matches,null);
  assert.deepEqual(published.bins,[]);
  assert.deepEqual(releaseProbes(step(null,0,S)),{version:1,sampled:false,coverage:[[0,1]],
    matches:0,missing:0,groups:[],bins:[[0,0]]});
});

test('small counts and complements are withheld across the two margins and status splits',()=>{
  const small=panel([[['env_files',10,10]],[['vendor',9,9]]]);
  assert.deepEqual(small.groups,[]);
  assert.deepEqual(small.bins,[]);
  const status=panel([[['env_files',100,100],['vendor',10,9]]]);
  assert.equal(status.missing,null);
  assert.deepEqual(status.groups.map(g=>g.missing),[null,null]);
  const residual=panel([[['env_files',100,100]],[['vendor',20,1]]]);
  assert.equal(residual.missing,101);
  assert.deepEqual(residual.groups.map(g=>g.missing),[null,null]);
  const mixed=panel([[['env_files',40,30]],[['vendor',7,1]],[['phpunit',8,8]]]);
  assert.deepEqual(mixed.bins,[[0,40]]);
  assert.deepEqual(mixed.groups,[{kind:'env_files',matches:40,missing:null}]);
  const allowed=panel([[['env_files',40,30]],[['vendor',10,10]]]);
  assert.deepEqual(allowed.groups.map(g=>g.missing),[30,10]);
  for(const p of [small,status,residual,mixed,allowed])assert.deepEqual(checkedProbes(p),p);
  assert.throws(()=>checkedProbes({...small,bins:[[0,10]]}));
  assert.throws(()=>checkedProbes({...allowed,bins:[[2,20]]}));
  assert.throws(()=>checkedProbes({...allowed,groups:[{kind:'raw-path',matches:30,missing:0}]}));
  assert.throws(()=>checkedProbes({...allowed,groups:[{kind:'vendor',matches:40,missing:39}]}));
  const extra={...allowed,secret:'private',groups:allowed.groups.map(g=>({...g,identifier:'secret'}))};
  assert.deepEqual(checkedProbes(extra),allowed);
});

const schema=await readFile(new URL('../services/cloudflare-edge/schema.sql',import.meta.url),'utf8');
async function prepare(start) {
  const sqlite=new DatabaseSync(':memory:');
  sqlite.exec(schema);
  const db={sqlite,prepare(q){
    const st=sqlite.prepare(q);let args=[];
    return {bind(...values){args=values;return this;},all(){return {results:st.all(...args)};},
      first(){return st.get(...args);},run(){return st.run(...args);}};
  },batch(seq){return seq.map(s=>s.run());}};
  const prev=advance(null,midnight,midnight+M,[]);
  prev.until=new Date(start).toISOString();
  // The scheduler drains every outstanding date from its December launch.
  for(let t=Date.parse('2026-12-25');t<midnight;t+=DAY) {
    db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed) VALUES (?,?,?,?)')
      .bind(new Date(t).toISOString().slice(0,10),t+DAY,0,'closed').run();
  }
  db.prepare('INSERT INTO edge_days(day,until_ms,limited,packed) VALUES (?,?,?,?)')
    .bind(day,start,0,await pack(prev)).run();
  return db;
}

test('existing daily write and hold publish only filtered aggregate probe counts, even on racing ticks',async()=>{
  const end=midnight+DAY,now=end+8*M;
  const db=await prepare(end-S),env={ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'stub'};
  const source=async()=>[row('/private/.env',24,1435,404,2),row('/private/.env',12,1437,403),
    row('/private/.env',200,1435,404,1,'CoolCodeCheck/1.0'),row('/api/v1/tools.json',500,1439,200)];
  await Promise.all([collect(env,now,source),collect(env,now,source)]);
  const saved=await unpack(db.prepare('SELECT packed FROM edge_days WHERE day=?').bind(day).first().packed);
  assert.deepEqual(saved.probes.slots,[[287,[['env_files',36,24]]]]);
  assert.equal(saved.requests,736);
  assert.equal(db.prepare('SELECT count(*) n FROM edge_trails').first().n,1);
  assert.deepEqual((await publicTrails(db,end+DAY-1)).days,[]);
  const released=(await publicTrails(db,end+DAY)).days[0];
  assert.deepEqual(released.probes,{version:1,sampled:true,coverage:[[287,288]],matches:36,missing:24,
    groups:[{kind:'env_files',matches:36,missing:24}],bins:[[287,36]]});
  assert.doesNotMatch(JSON.stringify(released),/private|\.env|pending|slots/);
  assert.equal((await publicHistory(db,end+DAY)).days[0].probes,undefined);
  db.prepare("UPDATE edge_trails SET runs=json_set(runs,'$.probes.groups[0].kind','unreviewed')").run();
  assert.equal((await publicTrails(db,end+DAY)).days[0].probes,undefined);
  db.sqlite.close();
});

test('limited fallback cannot invent timed observations and full repair replaces it once',async()=>{
  const end=midnight+DAY,now=end+8*M;
  const db=await prepare(end-S),env={ARCHIVE:db,ZONE_ANALYTICS_TOKEN:'stub'};
  await collect(env,now,async(_env,a,b,full)=>{
    if(full)throw Error('No timing');
    return [{clientRequestPath:'/.env',userAgent:'private',edgeResponseStatus:404,
      sampleInterval:1,requests:'100',bytes:'2000'}];
  });
  assert.equal((await publicTrails(db,end+DAY)).days[0].probes,undefined);
  await collect(env,now,async()=>[row('/.env',44,1439)]);
  assert.equal((await publicTrails(db,end+DAY)).days[0].probes.matches,44);
  db.sqlite.close();
});
