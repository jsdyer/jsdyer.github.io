import test from 'node:test';
import assert from 'node:assert/strict';
import {browserCharts,performanceModel,rankPerformance} from '../admin/field-model.mjs';
import {transferReading} from '../admin/tool-outcomes.mjs';
import {directoryRows} from '../admin/tool-performance.mjs';
import {programMix,checkHistory,fileTotals} from '../admin/checks-report.mjs';

const range={start:'2026-12-25',end:'2026-12-27'};
const catalog=['carecompass','atip','nightfinder','site','pwncheck-kanon'].map(id=>({id,title:id,access:'browser'}));
const counter={from:range.start,through:range.end,screening:{mode:'opens'},
  interactions:[{tool:'carecompass',views:1}],tools:[{tool:'nightfinder',views:6},{tool:'carecompass',views:3}]};
const loaded={tool:'carecompass',views:4,sources:[{source:'Google',count:2},{source:'Internal',count:2}],samples:11,lcpMs:510,inpMs:null};
const day=(day,...tools)=>({day,from:day+'T00:00:00Z',until:day+'T21:00:00Z',tools});
const captures=[day(range.start,loaded,{...loaded,tool:'site'},{...loaded,tool:'pwncheck-kanon'}),
  day(range.end,{...loaded,views:1,sources:[{source:'Direct or missing',count:1}],samples:4,lcpMs:4200,inpMs:15},
    {...loaded,tool:'atip',samples:56,inpMs:32,lcpMs:812})];
test('tool performance compares independent calendar dates and keeps smaller timing samples out of speed rankings',()=>{
  const model=performanceModel(captures,range,catalog,counter);
  assert.equal(model.days[1].gap,true);
  assert.equal(model.total,9);
  assert.equal(model.samples,71);
  assert.equal(model.external,4);
  assert.equal(model.rows.length,3);
  const [care]=rankPerformance(model,'selected','Google','compass');
  assert.equal(care.selected,2);
  assert.equal(care.opens,3);
  assert.equal(care.interactions,1);
  assert.equal(care.timings.length,2);
  assert.equal(care.lcpMs,510);
  assert.equal(care.inpMs,null);
  assert.deepEqual(rankPerformance(model,'inpMs').map(r=>r.id),['atip']);
  assert.equal(rankPerformance(model,'opens')[0].id,'nightfinder');
  assert.equal(rankPerformance(model,'opens')[0].loads,false);
});
test('missing browser, source and counter data cannot be matched to other dates or raw reports',()=>{
  for(const c of [undefined,{...counter,from:range.end},{...counter,screening:null}]) {
    const m=performanceModel(captures,range,catalog,c);
    assert.equal(m.available,false);
    assert.equal(m.rows[0].opens,null);
    assert.equal(m.rows[0].interactions,null);
  }
  assert.equal(performanceModel([],range,catalog,counter).covered,0);
  for(const bad of [[...captures,captures[0]],[day(range.start,loaded,loaded)],
    [day(range.start,{...loaded,samples:-1})],[day(range.end,{...loaded,inpMs:-1})]]) {
    assert.throws(()=>performanceModel(bad,range,catalog,counter),/inconsistent/);
  }
});
test('Data Drawer shows daily gaps, browser sources and separate timing evidence',()=>{
  const model=browserCharts(captures,range,catalog);
  assert.deepEqual(model.charts[0].rows.map(r=>r.value),[4,null,5]);
  const chart=id=>model.charts.find(r=>r.id==='browser-'+id);
  assert.equal(chart('external').choices.length,1);
  assert.equal(chart('external').choices[0].tab,'Google');
  assert.deepEqual(chart('inpMs').rows,[{label:'atip · '+range.end,value:32}]);
  assert.equal(browserCharts([],range,catalog).charts,undefined);
});
test('checks split cleanly by reported label and job coverage starts separately',()=>{
  const dayRow={from:range.start+'T08:00:00Z',until:range.start+'T14:00:00Z',checksFrom:range.start+'T12:00:00Z',
    bytes:5400,requests:500,crawlers:100,bots:[{family:'CoolCode checks',bytes:600,requests:10},{family:'ShapBot',bytes:900,requests:90}],
    checks:[{job:'Render checks',requests:3,bytes:250,hits:1}],files:[{path:'test',requests:6,hits:2,bytes:24}]};
  const mix=programMix(dayRow);
  assert.equal(mix.unlabelledBytes,3900);
  assert.equal(mix.otherBytes,900);
  assert.equal(mix.ownRequests,10);
  const jobs=checkHistory([dayRow,{gap:true}]);
  assert.match(jobs.note,/2 days/);
  assert.equal(jobs.jobs[0].requests,3);
  assert.equal(checkHistory([{...dayRow,checks:undefined}]),null);
  assert.equal(fileTotals([dayRow,{gap:true}],'test').hits,2);
  assert.equal(fileTotals([dayRow,{...dayRow,limited:true}],'test').hits,null);
});
test('Radar separates the first capture from subsequent additions, changes and removals',()=>{
  const first=range.start,changed=range.end,row={operator:'Operator',category:'AI_CRAWLER',first,changed};
  const data={asOf:changed,total:3,entries:[{...row,name:'A'},{...row,name:'B',changed:first},{...row,name:'C',first:changed}],
    removed:[{name:'D',date:changed}]};
  assert.deepEqual(directoryRows(data).map(r=>r.type),['Changed','Added','Removed','Initial']);
  assert.throws(()=>directoryRows({...data,entries:[{}]}));
});

test('monitor reports downloaded bytes separately from decoded bytes and tolerates old history',()=>{
  assert.equal(transferReading(undefined),'');
  assert.equal(transferReading({files:-1,body_bytes:2000,decoded_bytes:50000}),'');
  assert.match(transferReading({files:150,body_bytes:2000,decoded_bytes:50000}),/150 CoolCode.*2 kB transferred.*50 kB/);
});
