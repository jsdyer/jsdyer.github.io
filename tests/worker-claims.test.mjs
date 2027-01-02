import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';

const source=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker,routeSample,sealBotClaims,botClaimFeed}=await import('data:text/javascript;base64,'+
  Buffer.from(source+'\nexport {routeSample,sealBotClaims,botClaimFeed};').toString('base64'));
const api='api.coolcode.ca',original='coolcode-visitor-api.jeffdyer.workers.dev';
const agent='Mozilla/5.0 (compatible; Claude-User/1.0; +https://example.invalid/private-contact)';
const prefixes='["192.0.2.0/24","2001:db8:4::/48"]';
const minute=()=>Math.floor(Date.now()/60000);

function receiver(t){
  const db=new DatabaseSync(':memory:');
  t.after(()=>db.close());
  db.exec('CREATE TABLE crawler_lists(source TEXT PRIMARY KEY, fetched INTEGER, prefixes TEXT)');
  const list=(fetched=minute(),ranges=prefixes)=>
    db.prepare('INSERT OR REPLACE INTO crawler_lists VALUES(?,?,?)').run('claude',fetched,ranges);
  const url='https://receiver.invalid/coolcode-intake/v1';
  const d1=[],wire=[];
  const env={REPORTING_VPS:url+'#'+'a'.repeat(64),DB:new Proxy({},{
    get(_,key){d1.push(String(key));throw Error('Unexpected D1 operation');}
  })};
  t.mock.method(globalThis,'fetch',async (endpoint,init)=>{
    wire.push({endpoint,body:init?.body});
    const {items}=JSON.parse(init.body);
    return Response.json({results:items.map(([sql,args])=>({results:db.prepare(sql).all(...args)}))});
  });
  // Check after the background work completes. The Worker catches diagnostic failures.
  t.after(()=>{
    assert.deepEqual(d1,[]);
    for(const {endpoint,body} of wire){
      assert.equal(endpoint,url);
      assert.equal(JSON.parse(body).op,'batch');
      assert.doesNotMatch(body,/Claude-User\/1|private-|192\.0\.2\.|198\.51\.100\.|2001:db8|\.env|\/robots\.txt/i);
    }
  });
  function lookups(){
    return wire.flatMap(({body})=>JSON.parse(body).items).filter(([sql])=>/\bFROM\s+crawler_lists\b/i.test(sql));
  }
  async function invoke(path,{host=api,method='GET',ua=agent,peer='192.0.2.4',headers={},bindings=env}={}){
    const req=new Request('https://'+host+path,{method,headers:{
      'User-Agent':ua,'CF-Connecting-IP':peer,...headers
    }});
    req.cf={colo:'YVR',country:'CA'};
    const jobs=[];
    const response=await worker.fetch(req,bindings,{waitUntil:p=>jobs.push(p)});
    await Promise.all(jobs);
    return {status:response.status,headers:Object.fromEntries(response.headers),body:await response.text()};
  }
  return {db,list,wire,env,lookups,invoke};
}

test('claims use the edge peer and a cached VPS list, retaining only grouped counts',async t=>{
  const {db,list,env,lookups,invoke}=receiver(t);
  list();
  assert.equal((await invoke('/private-folder/.env?private-key=1',{method:'HEAD'})).status,404);
  db.exec('UPDATE worker_bot_minutes SET minute=minute-2');
  await invoke('/.env.private-suffix',{method:'HEAD',ua:'cLaUdE-uSeR/1.0',peer:'::ffff:192.0.2.5'});
  await invoke('/robots.txt?private-key=2',{host:original,peer:'2001:db8:4::8'});
  await invoke('/private-folder/.env/other',{host:original,peer:'198.51.100.3',
    headers:{'X-Forwarded-For':'192.0.2.5'}});
  await invoke('/private-folder?file=.env',{host:'private-host.invalid',method:'POST',peer:'2001:db8:5::1'});
  const reads=lookups();
  assert.equal(reads.length,1);
  assert.match(reads[0][0],/^SELECT fetched,\s*prefixes FROM crawler_lists WHERE source\s*=\s*\?/i);
  assert.deepEqual(reads[0][1],['claude']);
  const {claims,hosts}=await routeSample(env,'1h');
  assert.equal(hosts.reduce((n,row)=>n+row.calls,0),5);
  assert.deepEqual(claims.map(row=>[row.host,row.method,row.target,row.status,row.network,row.calls]).sort(),[
    ['api','HEAD','settings',404,'match',2],
    ['original','GET','robots',404,'match',1],
    ['original','GET','other',404,'outside',1],
    ['other','OTHER','other',404,'outside',1]
  ].sort());
  assert.deepEqual(db.prepare('PRAGMA table_info(worker_bot_minutes)').all().map(r=>r.name).sort(),
    ['bot','calls','host','method','minute','network','status','target']);
  assert.deepEqual((await routeSample(env,'1h',Date.now()+7200000)).claims,[]);
});

test('only the exact product token qualifies and privacy opt-outs precede even the list lookup',async t=>{
  const {env,wire,lookups,invoke}=receiver(t);
  for(const headers of [{'Sec-GPC':'1'},{DNT:'1'}])await invoke('/robots.txt',{headers});
  assert.equal(wire.length,0);
  const others=['OtherClaude-User/1','Claude-Users/1',
    'Claude-User-Preview/1','Mozilla/5.0 (+https://example.invalid/Claude-User/1.0)'];
  for(const ua of others)await invoke('/robots.txt',{ua});
  assert.equal(lookups().length,0);
  const report=await routeSample(env,'1h');
  assert.deepEqual(report.claims,[]);
  assert.equal(report.rows.reduce((n,row)=>n+row.calls,0),others.length);
});

test('missing, expired or invalid lists and Worker subrequests are inconclusive',async t=>{
  const {list,env,invoke,lookups}=receiver(t);
  await invoke('/robots.txt');
  list(minute()-1440);
  await invoke('/robots.txt',{bindings:{...env}});
  list(minute(),'["invalid"]');
  await invoke('/robots.txt',{bindings:{...env}});
  list();
  const fresh={...env};
  await invoke('/robots.txt',{bindings:fresh,headers:{'CF-Worker':'private-worker.invalid'}});
  await invoke('/robots.txt',{bindings:fresh});
  assert.equal(lookups().length,4);
  assert.deepEqual((await routeSample(env,'1h')).claims.map(r=>[r.network,r.calls]).sort(),
    [['match',1],['unavailable',4]]);
});

test('a claimed name does not change public errors, dashboard access or emergency preflight',async t=>{
  const {list,invoke,env}=receiver(t);
  list();
  const checks=[
    ['/private-folder/.env',{},404],
    ['/admin/vps?routes=1h',{},401],
    ['/event-backup',{method:'OPTIONS',headers:{Origin:'https://coolcode.ca'}},204]
  ];
  for(const [path,options,status] of checks){
    const baseline=await invoke(path,{...options,ua:'Example/1.0'});
    const claimed=await invoke(path,options);
    assert.equal(baseline.status,status);
    assert.deepEqual(claimed,baseline);
    if(status===204)assert.equal(claimed.headers['access-control-max-age'],'600');
  }
  const report=await routeSample(env,'1h');
  assert.deepEqual(report.legacy,[]);
  assert.equal(report.hosts[0].calls,6);
  assert.equal(report.claims.reduce((n,row)=>n+row.calls,0),3);
});

test('a list cannot be reused across bot products and ambiguous claims produce no verdict',async t=>{
  const {env,db,lookups,invoke}=receiver(t);
  for(const key of ['google','bing','gpt','search']){
    db.prepare('INSERT INTO crawler_lists VALUES(?,?,?)').run(key,minute(),
      ['bing','search'].includes(key)?'["198.51.100.0/24"]':prefixes);
  }
  for(const ua of ['Googlebot/2.1','bingbot/2.0','GPTBot/1.2','OAI-SearchBot/1.2',
    'Googlebot-Image/1.0','Googlebot/2.1 Bingbot/2.0'])await invoke('/',{ua});
  assert.equal(lookups().length,4);
  const {claims}=await routeSample(env,'1h');
  assert.deepEqual(claims.map(r=>[r.bot,r.network]).sort(),[
    ['Googlebot','match'],['Bingbot','outside'],['GPTBot','match'],['OAI-SearchBot','outside'],
    ['Googlebot-Image','match']].sort());
});

test('immutable cases combine both schemas once, respect closed days and protect small residuals',async t=>{
  const {env,db,invoke}=receiver(t);
  const m=Date.parse('2027-01-02T00:00:00Z')/60000;
  await sealBotClaims(env,m);
  const insert=(name,count,target='other',network='outside',date=m)=>
    db.prepare('INSERT INTO worker_bot_minutes VALUES(?,?,?, ?,?,?,?,?)')
      .run(date,name,'api','GET',target,404,network,count);
  db.prepare('INSERT INTO worker_claim_minutes VALUES(?,?,?,?,?,?,?)')
    .run(m,'original','HEAD','settings',404,'outside',7);
  insert('Claude-User',3,'settings');
  insert('Googlebot',9);
  insert('Bingbot',11,'settings');
  insert('Bingbot',9);
  insert('GPTBot',100,'settings','unavailable');
  insert('OAI-SearchBot',100,'settings','match');
  insert('Applebot',11,'other','outside',m+1440);
  assert.equal((await routeSample(env,'1h',m*60000)).claims.filter(r=>r.bot==='Claude-User').length,2);
  const read=async date=>(await botClaimFeed(env,date)).body.days;
  await sealBotClaims(env,m+2879);
  assert.deepEqual(await read(m+2879),[]);
  await sealBotClaims(env,m+2880);
  insert('Googlebot',10,'settings');
  await sealBotClaims(env,m+2881);
  assert.deepEqual(await read(m+2879),[]);
  assert.deepEqual(await read(m+2881),[{day:'2027-01-02',cases:[
    {source:'worker',bot:'Bingbot',outside:20,settings:null},
    {source:'worker',bot:'Claude-User',outside:10,settings:10}]}]);
  await sealBotClaims(env,m+4320);
  assert.deepEqual((await read(m+4320))[0].cases,[{source:'worker',bot:'Applebot',outside:11,settings:0}]);
  const response=await invoke('/public/bot-claims',{headers:{DNT:'1'}});
  assert.equal(response.status,200);
  assert.equal(JSON.parse(response.body).version,1);
  assert.equal((await invoke('/public/bot-claims?all=yes')).status,404);
  db.prepare('UPDATE worker_bot_days SET cases=?').run('[{"bot":"Unknown","outside":50}]');
  await assert.rejects(read(m+4320),/Unexpected bot aggregate/);
});
