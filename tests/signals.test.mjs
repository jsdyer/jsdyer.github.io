import assert from 'node:assert/strict';
import {test} from 'node:test';
import {automationSummary, dailySummary} from '../admin/signals.mjs';

const tools = [
  {tool:'site',views:400}, {tool:'cancon-atlas',views:36}, {tool:'datadrawer',views:9},
  {tool:'noticeguide',views:12}, {tool:'pwncheck-kanon',views:7}
];
const automation = {measured:30,checked:10,verified:3,declared:5,automated:4,total:19,flagged:6};
const window = {hours:24,tools,automation};
const from = '2026-12-23', through = '2026-12-25';
const report = {
  days:3,from,through,tools,
  daily:[{day:from,views:10},{day:'2026-12-24',views:400},{day:through,views:54}],
  automationDays:[
    {day:through,measured:16,checked:2,verified:1,declared:2,automated:1},
    {day:from,measured:8,checked:0,verified:0,declared:0,automated:0}
  ],
  countries:[
    {day:from,code:'CA',views:5}, {day:from,code:'other',views:1},
    {day:through,code:'CA',views:20}, {day:through,code:'DE',views:6}, {day:through,code:'unknown',views:2}
  ],
  networks:[{day:from,code:'access',views:10}, {day:through,code:'cloud',views:13},
    {day:through,code:'other',views:9}, {day:through,code:'unknown',views:7}]
};

test('automation counts eligible views separately from a deduplicated IP estimate', () => {
  assert.deepEqual(automationSummary(window), {...automation,views:45,hits:12,unmarked:18});
  const crowded = automationSummary({days:1,tools,automation:{...automation,total:null,flagged:null}});
  assert.deepEqual([crowded.total,crowded.flagged,crowded.hits],[null,null,12]);
  const zero = automationSummary({...window,automation:{
    ...automation,checked:0,verified:0,declared:0,automated:0,flagged:0
  }});
  assert.deepEqual([zero.checked,zero.hits,zero.unmarked],[0,0,30]);
});

test('missing, excessive or contradictory measurements never imply zero bots or any human count', () => {
  for (const invalid of [{measured:46},{measured:0},{checked:31},{checked:1},{verified:-1},{verified:null},
    {automated:23},{declared:0.5},{total:null},{total:31},{flagged:13},{flagged:0},{total:5}]) {
    assert.equal(automationSummary({...window,automation:{...automation,...invalid}}),null);
  }
  assert.equal(automationSummary({...window,automation:null}),null);
  assert.equal(automationSummary({...window,tools:tools.concat(tools[0])}),null);
});

test('daily trend pools covered views, distinguishes missing days and never adds IP estimates', () => {
  const result = automationSummary({...report,automation});
  assert.deepEqual([result.views,result.measured,result.hits,result.checked,result.unmarked],[45,24,4,2,20]);
  assert.deepEqual(result.trend.map(d=>d.hits),[0,undefined,4]);
  assert.ok(!('total' in result) && !('flagged' in result));
  for (const invalid of [{day:'2026-12-26'},{measured:11},{verified:1},{day:through}]) {
    const [today,first] = report.automationDays;
    assert.equal(automationSummary({...report,automationDays:[today,{...first,...invalid}]}), null);
  }
  assert.equal(automationSummary({...report,automationDays:[]}),null);
  assert.equal(automationSummary({...report,days:10000}),null);
});

test('daily country and network charts have independent coverage and respect the UTC selector', () => {
  const all = dailySummary(report,'countries');
  assert.deepEqual([all.measured,all.views],[34,464]);
  assert.deepEqual(all.rows,[['CA',25],['DE',6],['unknown',2],['other',1]]);
  assert.deepEqual(dailySummary(report,'networks').rows,[['cloud',13],['access',10],['other',9],['unknown',7]]);
  const first = dailySummary(report,'countries',from);
  assert.deepEqual([first.measured,first.views,first.rows],[6,10,[['CA',5],['other',1]]]);
  assert.equal(dailySummary(report,'networks','2026-12-24').measured,0);
  assert.equal(dailySummary(report,'countries','2026-12-26'),null);
  assert.equal(dailySummary({...report,hours:24},'networks'),null);
});

test('small named groups cannot leak across dates and arbitrary codes stay out', () => {
  const small = [{day:from,code:'CA',views:4},{day:through,code:'CA',views:4}];
  assert.equal(dailySummary({...report,countries:small},'countries'),null);
  for (const code of ['XX','ZZ','US/CA','ca','T1','192.0.2.123','',false]) {
    assert.equal(dailySummary({...report,countries:[{day:from,code,views:6}]},'countries'),null);
  }
  for (const invalid of [{code:'AS123'},{code:'residential'},{code:'CA'},{code:'__proto__'},
    {views:0},{views:11},{day:'2026-12-18'}]) {
    assert.equal(dailySummary({...report,networks:[{...report.networks[0],...invalid}]},'networks'),null);
  }
  assert.equal(dailySummary({...report,networks:report.networks.concat(report.networks[2])},'networks'),null);
});
