import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {audienceSummary,botSummary} from '../admin/audience.mjs';

const from = '2026-12-23', through = '2026-12-25';
const audience = {measured:120,clear:90,canada:40,access:60,canadaAccess:20,
  unique:{clear:50,canada:25,access:40,canadaAccess:15}};
const report = {
  days:3,from,through,daily:[{day:from,views:120},{day:'2026-12-24',views:15},{day:through,views:400}],
  audienceDays:[
    {day:from,measured:100,clear:10,canada:null,access:8,canadaAccess:null},
    {day:through,measured:120,clear:90,canada:40,access:60,canadaAccess:null}
  ],
  automationDays:[
    {day:from,measured:100,declared:88,verified:2,automated:0},
    {day:through,measured:120,declared:25,verified:1,automated:4}
  ],
  botDays:[
    {day:from,family:'Googlebot',views:10,verified:1},
    {day:through,family:'Googlebot',views:15,verified:1},
    {day:through,family:'GPTBot',views:7,verified:0},
    {day:through,family:'ChatGPT-User',views:3,verified:0},
    {day:through,family:'OAI-SearchBot',views:5,verified:0}
  ]
};
const today = {days:1,from:through,through,daily:report.daily.slice(-1),audience};
test('bot totals keep older signals outside family counts and honor the UTC picker',()=>{
  const s = botSummary(report);
  assert.deepEqual([s.views,s.verified,s.flagged],[40,2,120]);
  assert.deepEqual(s.rows[0],{family:'Googlebot',views:25,verified:2});
  assert.deepEqual(s.rows.map(r=>r.family),['Googlebot','GPTBot','OAI-SearchBot','ChatGPT-User']);
  assert.equal(botSummary(report,through).views,30);
  assert.equal(botSummary(report,from).rows.length,1);
  assert.equal(botSummary(report,'2026-12-24').flagged,null);
  assert.equal(botSummary({...report,automationDays:null}).flagged,null);
  assert.equal(botSummary({...report,botDays:[]}).views,0);
  assert.equal(botSummary({...report,botDays:null}),null);
  assert.equal(botSummary({...report,screening:{}}),null);
  assert.equal(audienceSummary({...report,screening:{}}),null);
});
test('the Admin allowlist covers the fixed bot families emitted by the Worker',async()=>{
  const source = readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
  const {botFamilies}=await import('data:text/javascript;base64,'+Buffer.from(source+'\nexport {botFamilies}').toString('base64'));
  const botDays = [...botFamilies].map(family=>({family,day:through,views:1,verified:1}));
  const result = botSummary({...today,botDays});
  assert.deepEqual(new Set(result.rows.map(r=>r.family)),botFamilies);
});
test('invalid client text, impossible counts and duplicate rows cannot leak through',()=>{
  const row = report.botDays[0];
  for (const changes of [{family:'Mozilla/5.0'},{family:'192.0.2.1'},{family:'<script>'},
    {day:'2026-12-20'},{verified:11},{views:101},{views:-3},{views:3.5}]) {
    assert.equal(botSummary({...report,botDays:[{...row,...changes}]}),null);
  }
  assert.equal(botSummary({...report,botDays:[row,row]}),null);
  for (const overrides of [{daily:[null]},{daily:[]},{daily:[...report.daily,report.daily[0]]},{hours:24}]) {
    assert.equal(botSummary({...report,...overrides}),null);
    assert.equal(audienceSummary({...report,...overrides}),null);
  }
});
test('audience comparisons honor daily thresholds independently and never add daily uniques',()=>{
  const summary = audienceSummary({...report,audience});
  assert.deepEqual([summary.measured,summary.clear,summary.ips],[220,100,undefined]);
  assert.deepEqual(summary.rows.map(r=>[r.key,r.views,r.minimum]),[
    ['canada',40,true],['access',68,false],['canadaAccess',null,true]
  ]);
  assert.equal(audienceSummary(report,from).clear,10);
  assert.equal(audienceSummary(report,through).rows[0].minimum,false);
  assert.equal(audienceSummary(report,'2026-12-24'),null);
  const row = report.audienceDays[0];
  for (const changes of [{access:4},{access:11},{measured:121},{canadaAccess:9},{clear:-1}]) {
    assert.equal(audienceSummary({...report,audienceDays:[{...row,...changes}]}),null);
  }
});
test('Today allows overlapping segments and keeps suppressed or invalid groups private',()=>{
  const s = audienceSummary(today);
  assert.deepEqual([s.clear,s.ips,s.rows.map(r=>r.ips)],[90,50,[25,40,15]]);
  for (const changes of [{access:61},{canada:4},{canadaAccess:26},{access:null},{clear:0},{clear:-1}]) {
    assert.equal(audienceSummary({...today,audience:{...audience,unique:{...audience.unique,...changes}}}),null);
  }
  const collision = audienceSummary({...today,audience:{...audience,
    unique:{clear:37,access:38,canada:25,canadaAccess:15}}});
  assert.equal(collision.rows[1].ips,38);
  const partial = audienceSummary({...today,daily:[{day:through,views:8500}],audience:{
    measured:8500,clear:8000,canada:7000,access:7000,canadaAccess:6000,
    unique:{clear:null,canada:null,access:null,canadaAccess:5900}}});
  assert.equal(partial.rows[0].views,7000);
  assert.equal(partial.ips,null);
  const small = {measured:14,clear:7,canada:null,access:null,canadaAccess:null};
  const hidden = audienceSummary({...today,audience:{...small,unique:{clear:3,canada:null,access:null,canadaAccess:null}}});
  assert.deepEqual(hidden.rows.map(r=>r.views),[null,null,null]);
  assert.equal(hidden.ips,3);
  assert.equal(audienceSummary({...today,audience:{...small,clear:0,unique:{clear:0,canada:null,access:null,canadaAccess:null}}}).ips,0);
  assert.equal(audienceSummary({...today,audience:{...small,unique:null}}).ips,null);
});
