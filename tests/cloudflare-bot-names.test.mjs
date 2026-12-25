import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {botSummary} from '../admin/audience.mjs';

const code=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {automationDetection,automationSignal,botTally,readBotDays,botFamilies}=await import('data:text/javascript;base64,'+
  Buffer.from(code+'\nexport {automationDetection,automationSignal,botTally,readBotDays,botFamilies}').toString('base64'));
const request=(agent,verifiedBot)=>({
  headers:new Headers({'User-Agent':agent}),
  cf:{botManagement:{verifiedBot},asn:16509,country:'CA'}
});

test('fixed bot labels preserve separate search, training, preview and user fetch declarations',()=>{
  const examples=[
    ['Googlebot','Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'],
    ['Googlebot','Googlebot-Image/1.0'],['Other Google','Google-InspectionTool/1.0'],
    ['Bingbot','bingbot/2.0'],['Other Bing','BingPreview/1.0b'],
    ['OAI-SearchBot','Mozilla/5.0 (compatible; OAI-SearchBot/1.4; +https://openai.com/searchbot)'],
    ['GPTBot','GPTBot/1.4'],['ChatGPT-User','ChatGPT-User/1.0; +https://openai.com/bot'],
    ['ClaudeBot','ClaudeBot/1.0'],['Claude-SearchBot','Claude-SearchBot/1.0'],['Claude-User','Claude-User'],
    ['PerplexityBot','PerplexityBot/1.0'],['Perplexity-User','Perplexity-User/1.0'],
    ['OAI-AdsBot','OAI-AdsBot/1.0'],['Amzn-SearchBot','Amzn-SearchBot/0.1'],['Amzn-User','Amzn-User/1.0'],
    ['Other crawler','Mozilla/5.0 FutureSearchBot/1.0 (+https://example.org)'],
    ['Amazonbot','Amazonbot'],['Applebot','Applebot/0.1'],['Bytespider','Bytespider'],
    ['Meta','meta-externalagent/1.1'],['Meta','facebookexternalhit/1.1'],
    ['Common Crawl','CCBot/2.0'],['Internet Archive','archive.org_bot'],
    ['DuckDuckGo','DuckDuckBot/1.1'],['Other search','Baiduspider/2.0'],
    ['SEO crawlers','AhrefsBot/7.0'],['Link previews','Slackbot-LinkExpanding 1.0'],
    ['Other crawler','Research-Crawler/1.0']
  ];
  for(const [family,agent] of examples) {
    const req=request(agent,false);
    const d=automationDetection(req);
    assert.deepEqual(d,{signal:[1,0,1,0],family},agent);
    assert.deepEqual(automationSignal(req),d.signal);
  }
  for(const [family,agent] of [['Headless browser','HeadlessChrome/132'],['Script','curl/8.0']])
    assert.deepEqual(automationDetection(request(agent)),{signal:[0,0,0,1],family});
});

test('each load counts once even when several markers occur. Verification alone supplies no name',()=>{
  const mixed='Mozilla/5.0 HeadlessChrome/128.0 Googlebot/2.1';
  assert.deepEqual(automationDetection(request(mixed,true)),{signal:[1,1,0,0],family:'Googlebot'});
  assert.deepEqual(automationDetection(request(mixed)),{signal:[0,0,1,0],family:'Googlebot'});
  assert.deepEqual(automationDetection(request('',true)),{signal:[1,1,0,0],family:'Unnamed verified bot'});
  for(const agent of ['','CUBOT X20 Chrome/129','CUBOT/11 Chrome/129','Robot/3.2','Mozilla Chrome/155 (+https://example.org/QuickBot/3.0)','Google Chrome ChatGPT','NewGooglebotClient/5',
    'Generic/1.0 (+https://example.com/Googlebot)','z'.repeat(1024)+' Bingbot']) {
    assert.deepEqual(automationDetection(request(agent)),{signal:[0,0,0,0],family:null});
  }
});

test('only independent daily family totals are stored, bounded on write and again when read',async t=>{
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  const db={prepare(q){return {
    args:[],bind(...args){this.args=args;return this},
    run(){return {results:sql.prepare(q).all(...this.args)}}
  }},async batch(rows){return rows.map(s=>s.run())}};
  const day='2026-12-24',next='2026-12-25';
  const add=(when,agent,verdict)=>db.batch(botTally(db,when,automationDetection(request(agent,verdict))));
  assert.deepEqual(await readBotDays(db,day,next),[]);
  assert.deepEqual(botTally(db,day,{family:'arbitrary crawler',signal:[0,0,1,0]}),[]);
  await add(day,'Chrome/130');
  await add(day,'Googlebot/2.1 (+https://private.example/account)',true);
  await add(day,'googlebot/1.0');
  await add(day,'GPTBot/1.0');
  await add(next,'Googlebot/2.1');
  const expected=[{day,family:'Googlebot',views:2,verified:1},{day,family:'GPTBot',views:1,verified:0}];
  assert.deepEqual(sql.prepare('SELECT * FROM bot_days ORDER BY day,views DESC').all().map(r=>({...r})),
    [...expected,{day:next,family:'Googlebot',views:1,verified:0}]);
  sql.prepare('INSERT INTO bot_days VALUES(?,?,?,?)').run(day,'unknown label',3,0);
  assert.deepEqual((await readBotDays(db,day,day)).map(r=>({...r})),expected);
});

test('every fixed Worker family can be displayed by the owner chart',()=>{
  const day='2026-12-24';
  const botDays=Array.from(botFamilies,family=>({day,family,views:1,verified:0}));
  const report=botSummary({from:day,through:day,daily:[{day,views:botDays.length}],botDays});
  assert.equal(report?.rows.length,botFamilies.size);
});
