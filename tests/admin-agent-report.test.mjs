import test from 'node:test';
import assert from 'node:assert/strict';
import {agentReport,agentRows,crawlerCsv,crawlerReport,renderAgents} from '../admin/agent-report.mjs';
import {reportGuide} from '../admin/report-guide.mjs';

const row=(label,views)=>({label,views});
const metrics={agentsBegan:'2026-12-25T00:00:00Z',hours:12,screening:{mode:'opens'},totalViews:20,
  agents:[row('Chrome/159',6),row('Firefox/131',5),row('Chrome/158',3),row('Unknown',1)]};
const checks={...metrics,from:'2026-12-25T00:00:00Z',through:'2026-12-25T12:00:00Z',
  crawlerChecksBegan:'2026-12-25T01:23:00Z',crawlerChecks:[
    {family:'OAI-SearchBot',status:'outside',views:2},
    {family:'OAI-SearchBot',status:'match',views:7,address:'DO_NOT_EXPORT'},
    {family:'Bingbot',status:'unavailable',views:1},
    {family:'Applebot',status:'unsupported',views:15}
  ]};

test('crawler checks use all recorded claims, and only comparisons count toward the match rate',()=>{
  const {reported,compared,matched,rows}=crawlerReport(checks.crawlerChecks);
  assert.deepEqual([reported,compared,matched],[25,9,7]);
  assert.deepEqual(rows.map(x=>x.family),['Applebot','OAI-SearchBot','Bingbot']);
  assert.deepEqual(rows[1],{family:'OAI-SearchBot',total:9,match:7,outside:2,unavailable:0,unsupported:0});
  const csv=crawlerCsv(checks);
  assert.match(csv,/OAI-SearchBot,9,7,2,0,0,2026-12-25 00:00,2026-12-25 12:00,2026-12-25 01:23,All recorded crawler claims/);
  assert.doesNotMatch(csv,/DO_NOT_EXPORT|Chrome/);
  assert.equal(crawlerCsv({...checks,screening:{mode:'all'}}),csv);
  assert.match(crawlerCsv({...checks,hours:null}),/Through UTC date \(inclusive\)/);
  assert.equal(crawlerCsv({...checks,crawlerChecksBegan:null}),'');
  assert.equal(crawlerCsv(metrics),'');
  const first=checks.crawlerChecks[0];
  for(const rows of [null,[null],[first,first],[{...first,family:'=1+2'}],[{...first,status:'verified'}],
    [{...first,views:-1}],[{...first,views:'2'}],[{...first,views:Number.MAX_SAFE_INTEGER},checks.crawlerChecks[1]]]){
    assert.equal(crawlerReport(rows),null);
    assert.equal(crawlerCsv({...checks,crawlerChecks:rows}),'');
  }
});

test('a software report covers only the selected traffic mode and respects partial measurement',()=>{
  assert.deepEqual(agentReport(metrics),{rows:metrics.agents,measured:15});
  assert.equal(agentReport(metrics,'all'),null);
  assert.equal(agentReport(metrics,'clear'),null);
  assert.equal(agentReport({...metrics,screening:undefined},'all').measured,15);
  assert.equal(agentReport({...metrics,screening:{mode:'clear'}},'clear').measured,15);
  assert.equal(agentReport({...metrics,agentsBegan:null}),null);
  assert.equal(agentReport({...metrics,agents:[]}).measured,0);
  for(const agents of [undefined,null,[null],[row('Unknown',21)],[row('Chrome/159',1),row('Chrome/159',2)],
    [row('<img>',5)],[row('Reported/3.1.2',2)],[row('Arbitrary free text',2)],[row('Other',-1)],
    [row('Other','2')],[row('Other',.5)],[row('Other products combined',5)]]){
    assert.equal(agentReport({...metrics,agents}),null);
  }
});

test('software search and grouping keep measured shares on the original basis',()=>{
  const report=agentReport(metrics);
  assert.deepEqual(agentRows(report.rows,true,''),[row('Chrome',9),row('Firefox',5),row('Unknown',1)]);
  assert.deepEqual(agentRows(report.rows,false,'  CHR '),[row('Chrome/159',6),row('Chrome/158',3)]);
  assert.deepEqual(agentRows(report.rows,true,'/158'),[row('Chrome',3)]);
  assert.equal(report.measured,15);
  assert.deepEqual(report.rows,metrics.agents);
  const labels=Array.from({length:100},(_,i)=>row('Chrome/'+i,1));
  labels.push(row('Other products combined',250));
  const full=agentReport({...metrics,totalViews:350,agents:labels});
  assert.equal(full.measured,350);
  assert.deepEqual(agentRows(full.rows,true),[row('Chrome',100),row('Other products combined',250)]);
  assert.equal(agentReport({...metrics,totalViews:400,agents:[...labels,row('Other',1)]}),null);
});

test('coverage and bot detection stay understandable before and after agent collection starts',t=>{
  function node(tag){
    return {tag,children:[],style:{setProperty(){}},value:'',
      append(...items){this.children.push(...items);},replaceChildren(){this.children=[];},setAttribute(){}};
  }
  const flatten=x=>typeof x==='string'?[{textContent:x}]:[x,...x.children.flatMap(flatten)];
  globalThis.document={createElement:node};
  t.after(()=>{delete globalThis.document;});
  for(const [data,match] of [[metrics,/15 of 20 site and tool opens covered/],
    [checks,/7 of 9 checked loads came from a listed address/],
    [{...checks,crawlerChecks:[]},/No crawler claims were recorded/],
    [{...metrics,agents:[]},/No software counts/],[{...metrics,agents:null},/unavailable/],
    [{...metrics,screening:undefined},/includes detected bots and refreshes/]]){
    const root=node('div');
    renderAgents(root,data);
    const all=flatten(root), words=all.map(x=>x.textContent).join(' ');
    assert.match(words,match);
    assert.match(words,/WebDriver/);
    assert.match(words,/Cloudflare/);
    assert.ok(all.some(r=>r.href==='#incidents'));
    if(data===metrics){
      assert.match(words,/cannot be checked retroactively/);
      assert.match(words,/6 · 40%/);
      assert.match(words,/Last 12 hours/);
    }
    if(data===checks){
      assert.match(words,/even those excluded by the traffic filter/);
      assert.match(words,/15 of 20 site and tool opens covered/);
      assert.match(words,/Download crawler checks CSV/);
      assert.match(words,/Cloudflare’s separate verified bot signal/);
      assert.doesNotMatch(words,/DO_NOT_EXPORT/);
    }
  }
  const guide=node('div');
  reportGuide(guide);
  const parts=flatten(guide);
  assert.ok(parts.some(x=>x.href==='#user-agents'));
  assert.match(parts.map(x=>x.textContent).join(' '),/every refresh.*no timed cooldown.*Filtered pageviews.*All recorded views/);
});
