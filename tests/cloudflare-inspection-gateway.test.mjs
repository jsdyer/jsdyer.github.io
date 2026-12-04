import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';
const source=await readFile(new URL('../services/cloudflare-visitor/gateway.js',import.meta.url),'utf8');
const adapter=await readFile(new URL('../services/cloudflare-visitor/inspection-gateway.js',import.meta.url),'utf8');
const {inspectionRoute:route,inspectionUpstream:upstream,inspectionParseReport:parse}=await import('data:text/javascript;base64,'+Buffer.from(source+'\n'+adapter+'\nexport {inspectionRoute,inspectionUpstream,inspectionParseReport};').toString('base64'));
const plan=p=>route(new URL('https://worker.example/api/inspectiontrail/'+p));
const initial='<input type="hidden" name="__VIEWSTATE" value="abc&amp;def"><input type="hidden" name="__EVENTVALIDATION" value="validation">';
const search='<span id="lblLastUploadDateTime">24 Nov, 2026 3:12 AM</span><span id="LblResultsCount">1</span><tr class="ResultsTableRow1"><td><a href="Details.aspx?Id1=123">A &amp; B</a></td><td class="ResultsTableAddress">Main Street</td></tr>';
const report='<span id="LblEstablishmentName">A &amp; B</span><span id="LblAddress">Main Street</span><table id="BoilWaterAdvisoryTable"><tr><td>Aug 19, 2026</td><td>Nov 18, 2026</td></tr></table><table id="InspectionTable"><span class="LabelInspectionDateStatus">Date Inspected: 24 Sep, 2026</span></td><td align="right">Closed at this inspection</td><td class="DetailsCellOuter"><span>Inspection summary</span><span class="LabelInspectionText">Finding &lt;script&gt;</span></td><td><a class="LinkInspectionText">DEFICIENT</a><span class="LabelInspectionHeader">Remedy</span><span class="LabelInspectionText">Repair it.</span></table><title>Disclaimer Footer</title>';
function mock(t,fn){const old=globalThis.fetch;globalThis.fetch=fn;t.after(()=>globalThis.fetch=old);}
test('strict inspection routes accept arbitrary search terms, reject duplicate keys and cross-source URLs',()=>{assert.equal(route(new URL('https://worker.example/other')),null);assert.equal(plan('search?q=Any%20New%20Cafe').inspectionQuery.q,'Any New Cafe');for(const path of ['search?q=a','search?q=test&q=two','search?url=https://private','report?q=test&id=../12','unknown?q=test'])assert.throws(()=>plan(path));assert.notEqual(plan('search?q=New').cacheKey,plan('report?q=New&id=123').cacheKey);});
test('session search is a bounded anonymous GET/POST and retains only trusted source cookies',async t=>{let calls=0;mock(t,async(url,o)=>{assert.equal(new URL(url).hostname,'novascotia.ca');assert.equal(o.redirect,'manual');if(calls++===0){assert.equal(o.method,'GET');assert.equal(o.headers.Cookie,undefined);return new Response(initial,{headers:{'Set-Cookie':'TS01514ef8=anonymous; Secure; HttpOnly'}});}assert.equal(o.method,'POST');assert.equal(o.headers.Cookie,'TS01514ef8=anonymous');const body=new URLSearchParams(o.body);assert.equal(body.get('__VIEWSTATE'),'abc&def');assert.equal(body.get('TxtEstablishmentName'),'Any Cafe');return new Response(search);});const result=await upstream(plan('search?q=Any%20Cafe'));assert.equal(calls,2);assert.equal(result.total,1);assert.equal(result.establishments[0].name,'A & B');assert.ok(!JSON.stringify(result).includes('anonymous'));});
test('report replay verifies ID membership and preserves issued/removed chronology and historical statuses',async t=>{let calls=0;mock(t,async()=>new Response([initial,search,report][calls++]));const data=await upstream(plan('report?q=Any&id=123'));assert.equal(calls,3);assert.equal(data.report.advisories[0].removed,'Nov 18, 2026');assert.equal(data.report.inspections[0].date,'24 Sep, 2026');assert.equal(data.report.inspections[0].findings[0].status,'DEFICIENT');assert.equal(data.report.inspections[0].findings[0].finding,'Finding <script>');assert.equal(data.report.inspections[0].annotation,'Closed at this inspection');});
test('arbitrary report IDs cannot trigger a direct source detail request',async t=>{let calls=0;mock(t,async()=>new Response(calls++===0?initial:search));await assert.rejects(()=>upstream(plan('report?q=Any&id=999')),e=>e.status===404);assert.equal(calls,2);});
test('changed source markup and source redirects fail closed',async t=>{mock(t,async()=>new Response('captcha'));await assert.rejects(()=>upstream(plan('search?q=Any')),e=>e.code==='inspection_source_changed');mock(t,async()=>new Response('',{status:302,headers:{Location:'https://elsewhere.example/'}}));await assert.rejects(()=>upstream(plan('search?q=Any')),e=>e.code==='inspection_source_unavailable');});
test('a missing remedy cannot silently drop a finding',()=>assert.throws(()=>parse(report.replace('<span class="LabelInspectionHeader">Remedy</span>',''),'123')));

test('shared report IDs preserve listings, count before the cap and still allow report lookup',async t=>{
  const row=search.slice(search.indexOf('<tr'));
  const header=search.slice(0,search.indexOf('<tr')).replace('>1</span>','>201</span>');
  const many=header+row+Array.from({length:199},(_,i)=>row.replace('Id1=123','Id1='+(1000+i))).join('')+
    row.replace('Main Street','Other town');
  let calls=0;
  mock(t,async()=>new Response([initial,many,initial,many,report][calls++]));
  const data=await upstream(plan('search?q=food'));
  assert.equal(data.total,201);
  assert.equal(data.establishments.length,200);
  assert.equal(data.truncated,true);
  assert.equal(data.establishments[0].shared_report,true);
  assert.equal(data.establishments[1].shared_report,undefined);
  assert.equal((await upstream(plan('report?q=food&id=123'))).report.address,'Main Street');
});
test('a missing listing still fails even when other listings share a report',async t=>{
  let calls=0;
  mock(t,async()=>new Response(calls++===0?initial:search.replace('>1</span>','>3</span>')+search.slice(search.indexOf('<tr'))));
  await assert.rejects(()=>upstream(plan('search?q=food')),e=>e.code==='inspection_source_changed');
});
test('retired current warnings never submits a hidden provincial action or silently substitutes a historical list',()=>{
  assert.throws(()=>plan('search?mode=current-warnings'),e=>e.status===410 && e.code==='inspection_mode_retired');
  assert.equal(plan('search?mode=warnings-year').inspectionQuery.mode,'warnings-year');
});
