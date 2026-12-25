import test from 'node:test';
import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {discoveryMatch,discoveryReport,evidenceCoverage,unpack,recent,calendar,dateRange,summarize,coverage,drawerHttp,sweepReport} from '../admin/edge-model.mjs';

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

function withEvidence(day) {
  const window={from:day.day+'T07:30:00Z',until:day.day+'T07:45:00Z',sampled:true};
  const family='SampleCrawler';
  day.verification={...window,requests:8,
    categories:[{category:'Unclassified',requests:5},{category:'Search Engine Crawler',requests:3}],
    byAgent:[{family,category:'Search Engine Crawler',requests:3},{family,category:'Unclassified',requests:2},
      {family:'No recognised name',category:'Unclassified',requests:3}]};
  day.firewall={...window,events:11,kinds:[{kind:'Browser Integrity Check',events:11}],
    networks:[{asn:0,events:2},{asn:64500,events:9}],referrers:[{domain:'Unknown',events:11}],
    agents:[{family,events:11}],statuses:[{status:403,events:11}],tools:[{tool:'planetpapers',events:11}]};
  day.responses={...window,events:7,kinds:[{kind:'page',events:5},{kind:'server',events:1},{kind:'client',events:1}],
    agents:[{family,events:7}],statuses:[{status:404,events:5},{status:500,events:1},{status:403,events:1}],
    tools:[{tool:'planetpapers',events:7}]};
  return day;
}
test('names retain each observed category, security events and errors never inflate HTTP traffic',()=>{
  const data=rows(withEvidence(day(range.start)),withEvidence(day(range.end)));
  const s=summarize(data);
  assert.equal(s.requests,20);
  assert.equal(s.verification.count,16);
  assert.equal(s.verification.verified,6);
  assert.equal(s.verification.byAgent.length,3);
  assert.equal(s.verification.byAgent.find(r=>r.family==='SampleCrawler'&&r.category==='Unclassified').requests,4);
  assert.equal(s.firewall.count,22);
  assert.equal(s.responses.count,14);
  assert.equal(s.responses.behind,true);
  const model=drawerHttp(data,[{id:'planetpapers',title:'Planet Papers'}]);
  const chart=id=>model.charts.find(c=>c.id==='http-'+id);
  const choice=(id,group)=>chart(id).choices.find(c=>c.id==='http-'+id+'-'+group);
  assert.deepEqual(chart('verification').rows.map(r=>r.value),[3,null,3]);
  assert.match(chart('firewall').insight,/07:30:00|07:30/);
  assert.match(chart('firewall').insight,/ends earlier than the HTTP totals/);
  assert.deepEqual(choice('firewall','networks').rows,[{label:'AS64500',value:18},{label:'Unknown network',value:4}]);
  assert.equal(choice('responses','tools').rows[0].label,'Planet Papers');
  assert.equal(choice('responses','kinds').unit,'error responses');
  assert.equal(choice('firewall','kinds').unit,'events');
  assert.equal(choice('responses','kinds').rows[0].label,'404 · missing page');
});
test('old captures, missing dates, and observed zero have distinct meanings',()=>{
  const b=withEvidence(day(range.end));
  Object.assign(b.firewall,{events:0,kinds:[],networks:[],referrers:[],agents:[],statuses:[],tools:[]});
  const data=rows(day(range.start),b);
  assert.equal(summarize(data).firewall.gaps,2);
  assert.equal(summarize(data.slice(0,1)).firewall,null);
  const events=drawerHttp(data,[]).charts.find(c=>c.id==='http-firewall');
  assert.deepEqual(events.rows.map(r=>r.value),[null,null,0]);
  assert.equal(events.rows.at(-1).partial,true);
  b.firewall.events=-1;
  assert.throws(()=>summarize(data));
  b.firewall.events=0;
  b.verification.from=b.verification.until;
  assert.throws(()=>summarize(data));
});

test('discovery preserves reported program and address pairs across packed, mixed windows',async()=>{
  const a=day(range.start,true),b=day(range.end),prior=day('2026-12-26');
  a.discoveryFrom=a.day+'T07:15:00Z';
  const first={label:'Site map',family:'CoolCode checks',requests:3,bytes:50,missing:0};
  a.discovery=[first,{...first,family:'No recognised name',requests:2}];
  b.discovery=[first,{...first,label:'Short lake record address',missing:2}];
  const packed=[b,prior,a].map(d=>gzipSync(JSON.stringify(d)).toString('base64'));
  const data=calendar(await unpack({...range,packed}),range);
  const result=discoveryReport(data);
  assert.equal(result.gaps,1);
  assert.equal(result.partial,2);
  assert.equal(result.sampled,true);
  assert.match(evidenceCoverage(result,'discovery'),/07:15.*2 partial days.*1 day without a capture.*estimated/);
  assert.equal(result.items.length,3);
  assert.deepEqual(result.items[0],{...first,requests:6,bytes:100});
  const matches=query=>result.items.filter(r=>discoveryMatch(r,query));
  assert.equal(matches('SITE map').length,2);
  assert.equal(matches('Coolcode').length,2);
  assert.equal(matches('checks lake')[0].missing,2);
  assert.equal(matches('No recognised name')[0].requests,2);
  assert.equal(matches('site lake').length,0);
  assert.equal(summarize(data).requests,30);
  assert.deepEqual(drawerHttp(data,[]),drawerHttp(rows(day(range.start,true),prior,day(range.end)),[]));
});

test('discovery distinguishes pre-start dates from empty observations and rejects invalid pairs',()=>{
  const a=day(range.start);
  assert.equal(discoveryReport(rows(a)),null);
  a.discovery=[];
  assert.deepEqual(discoveryReport(rows(a)).items,[]);
  assert.equal(discoveryReport(rows(a)).first,a.from);
  const row={label:'Page asset',family:'CoolCode checks',requests:2,bytes:80,missing:0};
  for (const discovery of [[row,row],[{...row,missing:3}],[{...row,bytes:-1}],[{...row,family:''}]])
    assert.throws(()=>discoveryReport(rows({...a,discovery})));
  assert.throws(()=>discoveryReport(rows({...a,discoveryFrom:a.until})));
});

test('possible crawler runs keep each daily highlight, ignore working data and preserve gaps',()=>{
  const a=day(range.start),b=day(range.end);
  const run={family:'SampleBot',tool:'flightweather',distinct:150,requests:190,minutes:4,ordered:true};
  a.sweepState={day:a.day,until:Date.parse(a.until)-60000,sampled:true,partial:true,
    best:[{...run,tool:'planetpapers',distinct:120,ordered:false},run],active:['discard-me'],pending:['discard-me']};
  b.sweepState={day:b.day,until:Date.parse(b.until),partial:true,sampled:false,best:[]};
  const data=rows(a,b),report=sweepReport(data);
  assert.equal(report.items.length,2);
  assert.match(report.coverage,/2 of 3 UTC days.*2 partial days.*sampled.*trail HTTP totals/);
  assert.equal(sweepReport(data.slice(1,2)),null);
  assert.deepEqual(sweepReport(data.slice(-1)).items,[]);
  const chart=drawerHttp(data,[{id:'flightweather',title:'Flight Weather'}]).charts.find(c=>c.id==='http-sweeps');
  assert.deepEqual(chart.rows.map(r=>r.value),[150,null,0]);
  assert.match(chart.choices[0].rows[0].label,/2026-12-25 · SampleBot · Flight Weather · 4 min · Directory order/);
  assert.equal(chart.choices[1].rows[0].value,190);
  assert.doesNotMatch(JSON.stringify(chart),/discard-me/);
  for(const bad of [{best:[run,run]}, {day:b.day}, {until:Date.parse(b.until)}, {best:[{...run,tool:'planetpapers'}]},
    {best:[{...run,distinct:99}]}, {best:[{...run,minutes:21}]}, {best:[{...run,requests:301}]}]) {
    const invalid=rows({...a,sweepState:{...a.sweepState,...bad}});
    assert.throws(()=>sweepReport(invalid));
    assert.equal(drawerHttp(invalid,[]).charts.some(c=>c.id==='http-sweeps'),false);
  }
});

test('private minute details preserve paired counts and ranges while incomplete evidence degrades locally',()=>{
  const d=day(range.start);
  const bins=[1,61,201].map(first=>({requests:50,distinct:40,positions:Array.from({length:40},(_,i)=>first+i)}));
  const run={family:'SampleBot',tool:'flightweather',minutes:3,requests:150,distinct:120,ordered:true};
  const evidence={start:430,errors:null,limited:0,bins};
  const inspect=(data,extra={})=>{
    const sweepState={day:d.day,until:Date.parse(d.until),partial:true,sampled:true,best:[{...run,evidence:data,...extra}]};
    return sweepReport(rows({...d,sweepState})).items[0];
  };
  const detail=inspect(evidence).detail;
  assert.equal(detail.start,430);
  assert.deepEqual(detail.bins[1],{requests:50,distinct:40,first:61,last:100});
  assert.equal(detail.errors,null);
  assert.equal(detail.limited,0);
  for (const bad of [undefined,{...evidence,start:478},{...evidence,start:419},{...evidence,bins:bins.slice(1)},
      {...evidence,bins:[{...bins[0],requests:70},...bins.slice(1)]}]) {
    assert.deepEqual(inspect(bad),{day:d.day,...run});
  }
  const overlapping=inspect({...evidence,bins:[bins[0],bins[0],bins[2]]});
  assert.ok(overlapping.detail.bins.every(bin=>!Object.hasOwn(bin,'first')));
  const generic=inspect({...evidence,errors:2,limited:-1},{ordered:false,tool:'planetpapers',distinct:101});
  assert.equal(generic.detail.errors,2);
  assert.equal(generic.detail.limited,null);
  assert.ok(generic.detail.bins.every(bin=>!Object.hasOwn(bin,'first')));
});
