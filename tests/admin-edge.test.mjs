import test from 'node:test';
import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {unpack,recent,calendar,dateRange,summarize,coverage,drawerHttp} from '../admin/edge-model.mjs';

const range={start:'2026-12-25',end:'2026-12-27'};
function day(day,limited=false) {
  const tool='planetpapers',path='/planetpapers/data/current.json';
  const data={requests:10,bytes:5000,crawlers:7,hits:limited?null:3};
  return {day,from:day+'T07:00:00Z',until:day+'T08:00:00Z',sampled:limited,partial:true,limited,...data,missing:5,
    large:1,tools:[{tool,...data,missing:5}],
    hours:[{hour:'07',...data,missing:5,large:1}],
    files:[{path,watched:true,missing:0,bytes:300,hits:limited?null:1,requests:1,crawlers:1,gets:limited?null:1,heads:limited?null:0,partialGets:limited?null:1}],
    bots:[{family:'ShapBot',requests:7,bytes:3500,large:1,missing:5,tools:[{tool,requests:6,missing:5}]}],
    countries:limited?[]:[{country:'CA',requests:10,bytes:5000}],errors:[{kind:'page',requests:5,crawlers:5}],
    statuses:[{status:404,requests:5},{status:200,requests:5}],cache:limited?[]:[{status:'hit',requests:3},{status:'miss',requests:7}]};
}
const rows=(...days)=>calendar({...range,days},range);
test('UTC windows stop at activation, reject reversed or excessively long periods',()=>{
  assert.deepEqual(recent(30,Date.parse(range.end)),range);
  assert.throws(()=>dateRange(range.end,range.start));
  assert.throws(()=>dateRange('2026-12-24','2026-12-25'));
  assert.throws(()=>dateRange('2026-12-25','2027-04-01'));
  assert.throws(()=>dateRange('2027-02-29','2027-02-29'));
  assert.deepEqual(dateRange('2027-01-01','2027-04-03'),{start:'2027-01-01',end:'2027-04-03'});
});
test('reordered snapshots preserve gaps, partial days and genuine zeroes',()=>{
  const a=day(range.start),b=day(range.end);
  b.files[0].watched=false;
  b.large=0;
  const data=rows(b,a);
  assert.deepEqual(data.map(r=>r.day),[range.start,'2026-12-26',range.end]);
  const s=summarize(data);
  assert.equal(s.gaps,1);
  assert.equal(s.requests,20);
  assert.equal(s.files[0].bytes,600);
  assert.equal(s.watched[0].bytes,300);
  assert.equal(s.bots[0].tools[0].missing,10);
  assert.equal(s.tools[0].missing,10);
  assert.equal(s.errors[0].crawlers,10);
  assert.equal(s.files[0].heads,0);
  assert.match(coverage(data,s),/1 missing day/);
  const model=drawerHttp(data,[]);
  assert.deepEqual(model.charts[0].rows.map(r=>r.value),[10,null,10]);
  assert.equal(summarize(rows()),null);
  assert.match(drawerHttp(rows(),[]).notice,/No days archived/);
});
test('partial dimensions stay unavailable across mixed collection periods',()=>{
  const data=rows(day(range.end),day(range.start,true));
  const s=summarize(data);
  assert.equal(s.requests,20);
  assert.equal(s.hits,null);
  assert.equal(s.files[0].gets,undefined);
  assert.equal(s.cache.length,0);
  assert.match(coverage(data,s),/sampled/);
  assert.equal(drawerHttp(data,[]).charts.some(c=>c.id==='http-hits'),false);
  assert.equal(summarize(data.slice(-1)).hits,3);
});
test('never merge duplicate, mismatched or malformed daily captures',()=>{
  const a=day(range.start);
  assert.throws(()=>rows(a,a));
  assert.throws(()=>rows({...a,until:'2026-12-26T00:01:00Z'}));
  assert.throws(()=>calendar({...range,end:'2026-12-26',days:[]},range));
  for (const modified of [{requests:-10},{hits:null},{crawlers:100},{files:null},{tools:[{...a.tools[0],bytes:'5000'}]}])
    assert.throws(()=>summarize(rows({...a,...modified})));
});

test('packed snapshots decode through the production gzip reader and reject bad members',async()=>{
  const a=day(range.start);
  a.hours=[{hour:'07',requests:0}];
  const packed=gzipSync(JSON.stringify(a)).toString('base64');
  const report=await unpack({...range,packed:[packed]});
  const data=calendar(report,range);
  const s=summarize(data);
  assert.equal(s.hours[0].bytes,0);
  assert.equal(s.hours[0].label,'2026-12-25 07:00');
  assert.equal(s.files[0].missing,0);
  await assert.rejects(unpack({...range,packed:[packed,'broken']}));
});
