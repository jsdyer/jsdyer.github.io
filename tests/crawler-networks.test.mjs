import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {publicReference,crawlerList,crawlerSources,crawlerEdition,crawlerAddress,crawlerMatch,crawlerVerdict}=await import(
  'data:text/javascript;base64,'+Buffer.from(source+'\nexport {publicReference,crawlerList,crawlerSources,crawlerEdition,crawlerAddress,crawlerMatch,crawlerVerdict}').toString('base64'));
test('the declared product chooses the exact feed, not a union of a provider’s networks',()=>{
  for(const [family,key] of Object.entries({
    'Amzn-SearchBot':'amznsearch','Amzn-User':'amznuser','OAI-AdsBot':'ads','OAI-SearchBot':'search',GPTBot:'gpt','ChatGPT-User':'chatgpt',Googlebot:'google',Bingbot:'bing',
    'PerplexityBot':'perplexity','Perplexity-User':'puser','Common Crawl':'cc',Amazonbot:'amazon',
    Applebot:'apple',ClaudeBot:'claude','Claude-SearchBot':'claude','Claude-User':'claude'
  })){
    assert.equal(crawlerList(family,'Other'),key);
    assert.ok(crawlerSources.get(key).startsWith('https://'));
  }
  assert.equal(crawlerList('Other Google','AdsBot-Google/1'),'special');
  assert.equal(crawlerList('Other Google','Google-InspectionTool/1'),'google');
  assert.equal(crawlerList('Other Google','Google-Read-Aloud/1'),undefined);
  assert.equal(crawlerList('DuckDuckGo','DuckDuckBot/1'),'duck');
  assert.equal(crawlerList('DuckDuckGo','DuckAssistBot/1'),undefined);
  assert.equal(crawlerList('Other crawler','Other'),undefined);
});
test('validate IPv4, IPv6, compressed forms, edge bits and exact hosts',()=>{
  const lists=['192.0.2.128/26','203.0.113.7/32','2001:db8:4::/47','2001:db8:7::9/128'];
  const match=ip=>crawlerMatch(crawlerAddress(ip),lists);
  for(const ip of ['192.0.2.128','192.0.2.191','203.0.113.7','2001:DB8:4::','2001:db8:5:ffff:ffff:ffff:ffff:ffff','2001:db8:7::9'])assert.equal(match(ip),'match');
  for(const ip of ['192.0.2.127','192.0.2.192','203.0.113.8','2001:db8:6::','2001:db8:7::8','::1'])assert.equal(match(ip),'outside');
  for(const bad of ['bad','1.2.3.256','1.2.03.4','127.0.0.1, 127.0.0.2','1.2.3.4:80','::1%eth0','1:1:1:1:1:1::1:1','1::2::3',':::1','1:2:3','',null])assert.equal(crawlerAddress(bad),null);
  assert.equal(crawlerMatch(crawlerAddress('::1'),[]),'unavailable');
});
test('an invalid prefix, address family mismatch or empty file invalidates the edition',()=>{
  const read=(entries,key='google')=>crawlerEdition(key,{creationTime:'2026-01-02T11:00:00.000000',prefixes:entries});
  for(const invalid of ['0.0.0.0/0','1.2.3.4/24','1.2.3.4','::1/128','1.2.3.4/33','1.2.3.4/032']){
    assert.equal(read([{ipv4Prefix:'192.0.2.0/24'},{ipv4Prefix:invalid}]),null);
  }
  assert.equal(read([]),null);
  assert.deepEqual(JSON.parse(read([{ipv4Prefix:'192.0.2.17'}],'amazon').prefixes),['192.0.2.17/32']);
  assert.ok(read([{ipv6Prefix:'2001:db8::/32'}]));
});
test('only the edge address and fresh lists qualify, no forwarding headers or remote requests',async t=>{
  t.mock.method(globalThis,'fetch',()=>{throw Error('must never fetch during a visit')});
  const db={prepare(q){
    assert.equal(q,'SELECT fetched,prefixes FROM crawler_lists WHERE source=?');
    return {bind(k){assert.equal(k,'search');return this},async first(){return {fetched:100,prefixes:'["192.0.2.0/24"]'}}};
  }};
  const check=(value,now=100,other={})=>crawlerVerdict(db,{headers:new Headers({'X-Forwarded-For':'192.0.2.6','CF-Connecting-IP':value,...other})},'search',now);
  assert.equal(await check('203.0.113.2'),'outside');
  assert.equal(await check('::ffff:192.0.2.6'),'match');
  assert.equal(await check('192.0.2.1',1539),'match');
  assert.equal(await check('192.0.2.1',1540),'unavailable');
  assert.equal(await check('192.0.2.1',100,{'CF-Worker':'worker.test'}),'unavailable');
  for(const a of ['2a06:98c0:3600::103','240.0.0.1','invalid',''])assert.equal(await check(a),'unavailable');
  assert.equal(globalThis.fetch.mock.callCount(),0);
});
test('the CCBot fallback must have a genuine recent fetch time and both address families',()=>{
  const sample={source:crawlerSources.get('cc'),fetched:5000,creationTime:'2026-09-01T12:00:00Z',
    prefixes:[{ipv4Prefix:'192.0.2.0/24'},{ipv6Prefix:'2001:db8::/32'}]};
  assert.equal(publicReference(sample,5001).fetched,5000);
  for(const override of [{fetched:5002},{fetched:3561},{source:'https://unrelated.test'},{prefixes:sample.prefixes.slice(1)}]){
    assert.equal(publicReference({...sample,...override},5001),null);
  }
});
