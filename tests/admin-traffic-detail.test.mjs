import test from 'node:test';
import assert from 'node:assert/strict';
import {missingKinds,serviceKinds} from '../admin/request-kinds.mjs';
import {asnReport,detailSlice,busyMinutes,requestReport} from '../admin/traffic-detail.mjs';
import {filterLabel,modeOf,matchesFilter,trafficSelection} from '../admin/traffic-filter.mjs';
import {toolTraffic,orderTraffic,trafficFields} from '../admin/tool-traffic.mjs';
import {rankingCsv} from '../admin/traffic-export.mjs';
import {website} from '../admin/drawer-model.mjs';

const from='2026-12-24T10:17:00.000Z', start=Date.parse(from)/60000;
const through='2026-12-24T11:17:00.000Z';
const row={minute:start+3,tool:'a',browser:'Chrome',nav:'navigate',reason:'clear',asn:852,network:'access',views:3};
const rows=[row,{...row,nav:'reload',views:2},{...row,nav:'unknown',views:1},
  {...row,reason:'WebDriver',views:4},{...row,minute:start+5,nav:'history',tool:'b',views:1}];
const diagnostics={began:from,rows,truncated:false,anomalies:[{minute:start+4,kind:'Rate limited',views:12}],
  bursts:[{minute:start+3,views:3,tools:1,estimate:1},{minute:start+5,views:1,tools:1,estimate:1}]};
const metrics={from,through,available_from:from,hours:1,diagnostics,totalViews:4,tools:[{tool:'a',views:3},{tool:'b',views:1}],
  intervals:[{slot:0,views:3},{slot:1,views:1}],
  screening:{mode:'opens',began:from,measured:10,recorded:11,included:4,flagged:4,reloads:2},
  asnsBegan:from,asns:[{asn:852,network:'access',views:3},{asn:0,network:'unknown',views:1}]};

test('filtered views match the returned mode, tool counts, timeline and exclusion reasons',()=>{
  assert.equal(matchesFilter(metrics,'opens'),true);
  assert.equal(matchesFilter(metrics,'clear'),false);
  assert.equal(matchesFilter(metrics,'all'),false);
  assert.equal(matchesFilter({...metrics,intervals:[]},'opens'),false);
  for (const patch of [{mode:'clear'},{mode:undefined},{flagged:3},{recorded:8},{included:2}])
    assert.equal(matchesFilter({...metrics,screening:{...metrics.screening,...patch}},'opens'),false);
  assert.equal(modeOf({...metrics,screening:{}}),'clear');
  assert.equal(filterLabel(modeOf(metrics)),'Filtered opens');
});

test('the same minute is included, excluded or unavailable according to the selected filter',()=>{
  const a=detailSlice(metrics,start,5,3);
  assert.deepEqual(a.included,[row]);
  assert.equal(a.excluded.length,3);
  assert.equal(a.anomalies[0].views,12);
  assert.equal(detailSlice(metrics,start+5,5,1).covered,1);
  const clear={...metrics,screening:{recorded:11}};
  assert.equal(detailSlice(clear,start,5,6).covered,6);
  const all={...metrics,totalViews:15,screening:null};
  assert.equal(detailSlice(all,start,5,14).covered,10); // older views have no details
  assert.equal(detailSlice(all,start,5,9),null);
  assert.equal(detailSlice(metrics,start-1,5,9),null);
  assert.equal(detailSlice(metrics,start+5,5,1).anomalies.length,0);
  assert.equal(detailSlice({...metrics,diagnostics:{...diagnostics,truncated:true}},start,5,3).truncated,true);
  assert.deepEqual(busyMinutes(metrics),diagnostics.bursts);
  assert.deepEqual(busyMinutes({...metrics,diagnostics:{...diagnostics,bursts:[{minute:start,views:2,tools:3,estimate:1}]}}),[]);
});

test('malformed network or client data is rejected instead of entering the dashboard',()=>{
  assert.equal(asnReport(metrics).measured,4);
  assert.equal(asnReport({...metrics,asns:[...metrics.asns,{asn:1,network:'cloud',views:1}]}),null);
  assert.equal(asnReport({...metrics,asns:[{asn:-1,network:'remaining',views:2}]}).measured,2);
  for(const patch of [{asn:'852'},{asn:-1},{nav:'text'},{reason:'unrecognized'},{browser:'Chrome/999.1'},{minute:start+60}])
    assert.equal(detailSlice({...metrics,diagnostics:{...diagnostics,rows:[{...row,...patch}]}},start,5,4),null);
});

test('independent interaction rankings retain first inputs from earlier page loads and disclose scope in CSV',()=>{
  const data={...metrics,interactionsBegan:from,interactions:[{tool:'c',views:5},{tool:'a',views:2}]};
  const report=toolTraffic(data,new Map([['noticeguide',{title:'Notice'}]]));
  assert.equal(report.total,4);
  assert.equal(report.interactionTotal,7);
  assert.equal(report.active.length,2);
  assert.equal(orderTraffic([...report.rows],'inputs')[0].id,'c');
  assert.equal(report.rows.find(r=>r.id==='noticeguide').inputs,null);
  assert.equal(trafficFields(report,data).columns[1],'Opens');
  const csv=rankingCsv(report.rows,report,data);
  assert.match(csv,/First interactions \(independent, filtered opens\)/);
  assert.match(csv,/Pageviews with known navigation/);
  assert.match(csv,/Unflagged refreshes/);
  assert.doesNotMatch(csv,/All pageviews screened/);
  assert.match(csv,/"Filtered opens",10,6,1,4,2/);
  assert.doesNotMatch(csv,/Chrome|852|WebDriver|Rate limited/);
  assert.equal(toolTraffic({...data,interactions:null},new Map()).hasInputs,false);
});

test('Data Drawer marks the first incomplete day and never claims a raw milestone for filtered totals',()=>{
  const data={...metrics,hours:undefined,from:'2026-12-24',through:'2026-12-25',available_from:'2026-12-24',days:2,
    daily:[{day:'2026-12-24',views:4}],lifetime:{tools:1000,site:0,views:1000,outside:996}};
  const model=website(data,[]);
  assert.equal(model.mode,'opens');
  assert.equal(model.charts[0].rows[0].partial,true);
  assert.match(model.notice,/4 of 11/);
  assert.doesNotMatch(model.charts[1].insight,/all-time/);
  assert.throws(()=>website({...data,screening:{measured:0}},[]));
});

test('flagged reloads and flagged unknown loads appear only under automation, even when an unrelated tool had an interaction',()=>{
  const detail=[...rows.slice(0,3),{...row,reason:'WebDriver',nav:'reload',views:4},
    {...row,reason:'WebDriver',nav:'unknown',views:5}];
  for(const [mode,measured,included,expected,column] of [
    ['automation',15,9,detail.slice(3),'Flagged views'],['reloads',9,2,[detail[1]],'Refreshes']
  ]) {
    const data={...metrics,totalViews:included,tools:[{tool:'a',views:included}],intervals:[{slot:0,views:included}],
      screening:{mode,recorded:15,measured,included,began:from},diagnostics:{...diagnostics,rows:detail},
      interactionsBegan:from,interactions:[{tool:'c',views:5}]};
    assert.equal(matchesFilter(data,mode),true);
    assert.equal(matchesFilter(data,'opens'),false);
    assert.equal(matchesFilter({...data,tools:[]},mode),false);
    const slice=detailSlice(data,start,5,included);
    assert.deepEqual(slice.included,expected);
    assert.equal(slice.excluded.reduce((n,r)=>n+r.views,0),15-included);
    const ranking=toolTraffic(data,new Map());
    assert.equal(ranking.hasInputs,false);
    assert.deepEqual(ranking.rows.map(t=>t.id),['a']);
    assert.equal(trafficFields(ranking,data).columns[1],column);
    const csv=rankingCsv(ranking.rows,ranking,data);
    assert.ok(csv.includes(filterLabel(mode)));
    assert.doesNotMatch(csv,/First interactions|WebDriver/);
    const daily={...data,hours:undefined,from:'2026-12-24',through:'2026-12-24',available_from:'2026-12-24',
      days:1,daily:[{day:'2026-12-24',views:included}]};
    const model=website(daily,[]);
    assert.ok(model.period.startsWith(filterLabel(mode)));
    assert.match(model.source,mode==='reloads'?/marked as reloads/:/flagged as automated/);
    if(mode==='reloads'){
      assert.match(csv,/Pageviews with known navigation/);
      assert.match(model.notice,/6 without navigation data/);
      assert.equal(matchesFilter({...daily,screening:{...data.screening,reloads:9}},mode),false);
    }
    const zero={...daily,tools:[],daily:[],totalViews:0,screening:{...data.screening,included:0}};
    assert.equal(matchesFilter(zero,mode),true);
    assert.equal(website(zero,[]).metrics[0][0],0);
    assert.throws(()=>website({...zero,screening:{...zero.screening,measured:0}},[]),/No measured traffic/);
  }
});

test('a dashboard selection updates both controls and resets for a new owner session',t=>{
  class Select extends EventTarget {replaceChildren(...options){this.options=options.map(o=>o.value)}}
  globalThis.Option = class {constructor(label,value){this.value=value}};
  t.after(()=>delete globalThis.Option);
  const bind=trafficSelection({availableFilters:['clear','opens','reloads','automation'],interactionsBegan:from});
  const session=new AbortController();
  const a=new Select(),b=new Select();
  let count=0;
  for(const s of [a,b]) bind(s,session.signal,()=>count++);
  assert.equal(a.value,'opens');
  assert.deepEqual(a.options,['opens','clear','all','automation','reloads']);
  assert.deepEqual(a.options,b.options);
  a.value='automation';
  a.dispatchEvent(new Event('change'));
  assert.equal(b.value,'automation');
  b.value='reloads';
  b.dispatchEvent(new Event('change'));
  assert.equal(a.value,'reloads');
  b.value='clear';
  b.dispatchEvent(new Event('change'));
  assert.equal(a.value,'clear');
  assert.equal(count,6);
  session.abort();
  a.value='all';a.dispatchEvent(new Event('change'));
  assert.equal(count,6);
  trafficSelection({availableFilters:['clear','opens']})(a,new AbortController().signal,()=>{});
  assert.equal(a.value,'clear');
  assert.deepEqual(a.options,['opens','clear','all']);
});

test('the overview and spike inspector separate browser reports from service failures without relying on pageviews',()=>{
  const anomalies=[...missingKinds.values(),...serviceKinds].map((kind,i)=>({minute:start+i,kind,views:i+1}));
  const data={...metrics,totalViews:0,diagnostics:{...diagnostics,rows:[],anomalies}};
  const report=requestReport(data);
  assert.equal(report.missing.length,missingKinds.size);
  assert.equal(report.errors.length,serviceKinds.size);
  assert.deepEqual(requestReport({...data,screening:null}),report);
  const slice=detailSlice(data,start+missingKinds.size-1,2,0);
  assert.equal(slice.requests.missing.length,1);
  assert.equal(slice.requests.errors.length,1);
  assert.deepEqual(slice.anomalies,slice.requests.kinds);
  for (const patch of [{minute:start-1},{minute:start+60},{views:0},{kind:'/private'}]) {
    const bad={...data,diagnostics:{...data.diagnostics,anomalies:[{...anomalies[0],...patch}]}};
    assert.equal(requestReport(bad),null);
    assert.equal(detailSlice(bad,start,5,0).anomalies,null);
  }
});

test('daily request reports include the end date and keep older grouped categories without exposing raw paths',()=>{
  const day='2026-12-24';
  const first={day,kind:'404 · configuration path',views:2};
  const report={from:day,through:'2026-12-25',requestsBegan:from,totalViews:0,
    requestDays:[first,{day,kind:'Unknown route',views:1},{day:'2026-12-25',kind:'404 · hidden path',views:3}]};
  assert.deepEqual(requestReport(report).days,[
    {label:'2026-12-25',views:3,missing:3,errors:0},
    {label:day,views:3,missing:2,errors:1}
  ]);
  assert.deepEqual(requestReport({...report,requestDays:[]}).kinds,[]);
  for (const requestDays of [null,[first,first],[{...first,kind:'404 · /private'}],
    [{...first,day:'2026-12-26'}],[{...first,day:'2026-12-23'}],[{...first,day:from}]])
    assert.equal(requestReport({...report,requestDays}),null);
});
