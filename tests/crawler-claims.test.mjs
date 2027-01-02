import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const src=readFileSync(new URL('../services/cloudflare-visitor/crawler-networks.js',import.meta.url),'utf8');
const {workerClaim,workerClaimSources,crawlerSources,crawlerList}=await import(
  'data:text/javascript;base64,'+Buffer.from(src+
    '\nexport {workerClaim,workerClaimSources,crawlerSources,crawlerList};').toString('base64'));

test('Worker products have fixed canonical labels and use only the existing published lists',()=>{
  const products={
    search:['OAI-SearchBot'],ads:['OAI-AdsBot'],gpt:['GPTBot'],chatgpt:['ChatGPT-User'],
    amazon:['Amazonbot'],amznsearch:['Amzn-SearchBot'],amznuser:['Amzn-User'],
    claude:['ClaudeBot','Claude-SearchBot','Claude-User'],
    perplexity:['PerplexityBot'],puser:['Perplexity-User'],
    apple:['Applebot'],bing:['Bingbot'],cc:['CCBot'],duck:['DuckDuckBot'],duckassist:['DuckAssistBot'],
    google:['Googlebot','Googlebot-Image','Googlebot-Video','GoogleOther','GoogleOther-Image',
      'GoogleOther-Video','Google-InspectionTool','Google-CloudVertexBot'],
    special:['AdsBot-Google','AdsBot-Google-Mobile','Mediapartners-Google','Storebot-Google','Google-Safety']
  };
  assert.deepEqual([...crawlerSources.keys()].sort(),Object.keys(products).sort());
  assert.deepEqual([...workerClaimSources.keys()].sort(),Object.values(products).flat().sort());
  for(const [source,bots] of Object.entries(products)){
    for(const bot of bots){
      assert.equal(workerClaimSources.get(bot),source);
      for(const ua of [bot,bot.toUpperCase()+'/2.1',
        'Mozilla/5.0 (compatible; '+bot.toLowerCase()+'/1.0; +https://example.invalid/info)']){
        assert.deepEqual(workerClaim(ua),{bot,source},ua);
      }
    }
  }
  assert.equal(crawlerList('Common Crawl','CCBot/2'),'cc');
  assert.equal(crawlerList('DuckDuckGo','DuckAssistBot/1'),undefined);
  assert.equal(crawlerList('Other Bing','BingPreview/1'),undefined);
});

test('DuckAssistBot uses its own Worker feed while browser names remain unchanged',async()=>{
  const labels=readFileSync(new URL('../services/cloudflare-visitor/agent-label.js',import.meta.url),'utf8');
  const {agentLabel}=await import('data:text/javascript;base64,'+
    Buffer.from(labels+'\nexport {agentLabel};').toString('base64'));
  for(const [bot,source,version,websiteList] of [
    ['DuckAssistBot','duckassist','1.2',undefined],['DuckDuckBot','duck','1.1','duck']
  ]){
    const name=bot.toLowerCase();
    const agent=bot+'/'+version+'; (+http://duckduckgo.com/'+name+'.html)';
    assert.deepEqual(workerClaim(agent),{bot,source});
    assert.equal(crawlerSources.get(source),'https://duckduckgo.com/'+name+'.json');
    const product=agentLabel({headers:new Headers({'User-Agent':agent})});
    assert.equal(product,bot+'/1');
    assert.equal(crawlerList('DuckDuckGo',product),websiteList);
  }
  assert.equal(workerClaim('DuckAssistBot/1.2 DuckDuckBot/1.1'),null);
});

test('compatibility markers, surrounding browser tokens and links do not claim another network',()=>{
  for(const [agent,bot] of [
    ['Mozilla/5.0 (compatible; Applebot/0.1; like Googlebot; +http://www.apple.com/go/applebot)','Applebot'],
    ['Mozilla/5.0 (KHTML, like Gecko) Safari/605.1.15 (Applebot/0.1; +https://example.invalid/)','Applebot'],
    ['Mozilla/5.0 (Linux; Android; Storebot-Google/1.0) AppleWebKit/537.36 Chrome/131.0','Storebot-Google'],
    ['Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)','Bingbot'],
    ['Mozilla/5.0; compatible; OAI-SearchBot/1.4; +https://openai.com/searchbot; robots.txt','OAI-SearchBot'],
    ['CCBot/2.0 (https://commoncrawl.org/faq/)','CCBot'],
    ['DuckDuckBot/1.1; (+https://example.invalid/Claude-User/1.0)','DuckDuckBot'],
    ['Claude-User/1.0 (compatible; cLaUdE-uSeR/1.0; +https://example.invalid/?agent=CCBot)','Claude-User']
  ])assert.deepEqual(workerClaim(agent),{bot,source:workerClaimSources.get(bot)},agent);
});

test('unsupported names, instructions for robots.txt and ambiguous claims remain unknown',()=>{
  for(const ua of [
    null,undefined,{},true,'','Mozilla/5.0 (KHTML, like Gecko) Chrome/130 Safari/537.36',
    'Googlebot-News','Google-Extended','Applebot-Extended','Google-Read-Aloud','APIs-Google',
    'AdsBot-Google-Mobile-Apps','Googlebot-Mobile','DuckAssistBot-Preview','BingPreview','adidxbot',
    'MicrosoftPreview','msnbot','Common Crawl','DuckDuckGo','Other Google','Bing','Anthropic',
    'OtherClaude-User/1','Claude-Users/1','Claude-User-Preview/1','Claude-User/user/path',
    'notCCBot/1.0','CCBot+other/1','CCBot/','CCBot/1.0@invalid.example','CCBot/1.0/2',
    'Mozilla/5.0 (+https://example.invalid/Claude-User/1.0)',
    'https://example.invalid/a;(CCBot/1.0)','Mozilla/5.0 (+//example.invalid/path;CCBot/1.0)',
    'mailto:help@example.invalid?subject=(CCBot)','contact=CCBot/2','like Googlebot',
    'Applebot/0.1 Googlebot/2.1','bingbot/2.0; CCBot/2.0','Claude-User/1.0 ClaudeBot/1.0',
    'Googlebot/2.1 Storebot-Google/1.0','OAI-SearchBot/1.4,GPTBot/1.4',
    'DuckAssistBot/1.0 Claude-User/1','CCBot/1\nClaude-User/1','Claude-User/1.0 '+ 'x'.repeat(2100)
  ])assert.equal(workerClaim(ua),null,String(ua).slice(0,100));
});
