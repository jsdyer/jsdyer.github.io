import test from 'node:test';
import assert from 'node:assert/strict';
import {agentReport,agentRows,renderAgents} from '../admin/agent-report.mjs';

const row=(label,views)=>({label,views});
const metrics={agentsBegan:'2026-12-25T00:00:00Z',hours:12,screening:{mode:'opens'},totalViews:20,
  agents:[row('Chrome/159',6),row('Firefox/131',5),row('Chrome/158',3),row('Unknown',1)]};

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
      assert.match(words,/6 · 40%/);
      assert.match(words,/Last 12 hours/);
    }
  }
});
