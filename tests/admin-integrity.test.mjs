import test from 'node:test';
import assert from 'node:assert/strict';
import {integrityData,integritySummary} from '../admin/integrity.mjs';
import {describe} from '../admin/overview.mjs';

const at='2026-12-16T02:00:00Z',now=Date.parse(at);
const catalog=[{id:'bus',title:'Bus tracker'},{id:'map',title:'Map'}];
const check={key:'first',url:'https://coolcode.ca/bus/status.json',label:'Stops',unit:'stops',baseline:['2026-12-16',100],observed:['2026-12-16',100]};
const make=()=>({checked_at:at,integrity:{version:1,checked_at:at,directory_warning:'',changed_definitions:[],recovered:[],expected_checks:1,
  tools:[{id:'bus',mode:'snapshot',checks:[structuredClone(check)],reconciled:true},{id:'map',mode:'local',checks:[]}]}});

test('distinguish coverage from findings and expire a saved pass',()=>{
  const data=integrityData(make(),catalog);
  assert.deepEqual([data.measured,data.counted,data.deep,data.flagged.length],[1,1,1,0]);
  assert.equal(describe('integrity',data,now).level,'quiet');
  assert.match(integritySummary(data,now).note,/1 of 2/);
  assert.equal(integritySummary(data,now+7200001).label,'Unknown');
  assert.match(integritySummary(data,now-301000).warning,/future/);
});

test('issues are grouped per tool and retain evidence even when stale',()=>{
  const input=make();
  Object.assign(input.integrity.tools[0].checks[0],{issues:['count fell to zero'],since:at,runs:2,observed:['2026-12-16',0]});
  input.integrity.tools[0].directory='Duplicate entry';
  const data=integrityData(input,catalog);
  assert.equal(data.flagged.length,1);
  assert.equal(data.active.length,2);
  assert.equal(integritySummary(data,now).level,'urgent');
  assert.match(integritySummary(data,now+8000000).text,/Bus tracker/);
});

test('missing, incomplete or inconsistent reports cannot give an all clear',()=>{
  assert.equal(integrityData({},catalog),null);
  for(const update of [d=>d.tools[0].checks.pop(),d=>d.tools.push(d.tools[0]),
    d=>d.tools[0].checks[0].observed=null,d=>d.tools[0].checks[0].observed[1]=-1,
    d=>d.tools[0].checks[0].issues=[],d=>d.checked_at='invalid']) {
    const report=make();update(report.integrity);
    assert.equal(integrityData(report,catalog),null);
  }
  const data=integrityData(make(),catalog.slice(0,1));
  assert.equal(integritySummary(data,now).level,'review');
  assert.match(integritySummary(data,now).text,/different tools/);
});

test('field descriptions work with older reports and reject malformed content', () => {
  const report=make();
  const row=report.integrity.tools[0].checks[0];
  row.scope='routes and stop names';
  assert.equal(integrityData(report,catalog).rows[0].checks[0].scope, row.scope);
  row.scope=['malformed'];
  assert.equal(integrityData(report,catalog),null);
});

test('count tools once and distinguish the scheduled subset from other gaps',()=>{
  const report=make(), d=report.integrity;
  report.rows=[{tool_ids:['bus','station']},{tool_ids:['station']}];
  const others=['station','archive'].map(id=>({id,title:id}));
  for(const {id} of others)d.tools.push({id,checks:[{...check,key:id}]});
  d.tools[0].checks[0].scope='stop IDs';
  d.tools[0].checks.push({...check,key:'same file'},{...check,key:'other file',url:'https://coolcode.ca/bus/index.json'});
  d.expected_checks=5;
  const view=integrityData(report,catalog.concat(others));
  assert.deepEqual([view.measured,view.deep,view.pending,view.scheduledPending,view.partial],[3,1,2,1,1]);
  const bus=view.rows.find(r=>r.id==='bus');
  assert.deepEqual([bus.covered,bus.files],[1,2]);
  assert.equal(view.rows.find(r=>r.id==='map').pending,false);
  const sameFile=structuredClone(report);
  sameFile.integrity.tools[0].checks.pop();
  sameFile.integrity.expected_checks--;
  assert.equal(integrityData(sameFile,catalog.concat(others)).partial,1);
  assert.equal(integrityData(make(),catalog).scheduledPending,null);
  d.tools[1].reconciled=true;
  assert.equal(integrityData(report,catalog.concat(others)),null);
});

function visitorSample(phone='pass',desktop='pass'){
  const report=make();
  report.visitor_checks={version:1,expected:1,checked_at:at,
    cases:{bus:{task:'Open the route and keep the selected stop',screens:{360:phone,1280:desktop}}}};
  return report;
}
test('a mobile visitor failure is visible even when source totals are healthy',()=>{
  const report=visitorSample('task','pass');
  const view=integrityData(report,catalog);
  assert.equal(view.flagged[0].id,'bus');
  assert.equal(view.flagged[0].issues.length,0);
  assert.equal(view.flagged[0].visitor.screens[1280],'pass');
  assert.equal(view.measured,1);
  assert.equal(view.active.length,1);
  const summary=integritySummary(view,now);
  assert.equal(summary.level,'urgent');
  assert.match(summary.text,/selected stop/);
  Object.assign(report.integrity.tools[0].checks[0],{issues:['Invalid count'],since:at,runs:1});
  assert.equal(integrityData(report,catalog).flagged.length,1);
});
test('missing or stale browser evidence never converts to an all clear',()=>{
  for (const damage of [
    v=>v.expected++, v=>v.checked_at='2026-12-01T01:00:00Z', v=>delete v.cases.bus.screens[360],
    v=>v.cases.bus.screens[360]='arbitrary text', v=>v.cases.bus.screens[1280]='unavailable',
    v=>{v.cases.unknown=v.cases.bus;delete v.cases.bus;}
  ]){
    const report=visitorSample();
    damage(report.visitor_checks);
    const view=integrityData(report,catalog);
    assert.equal(view.measured,1);
    assert.equal(view.flagged.length,0);
    assert.equal(integritySummary(view,now).level,'review');
  }
  const retried=integrityData(visitorSample('retry','pass'),catalog);
  assert.equal(retried.visitors.checks.get('bus').screens[360],'retry');
  assert.equal(integritySummary(retried,now).level,'quiet');
});

test('Doctor Compass keeps a guide reading without a second directory listing',()=>{
  const input=make();
  const row={id:'doctorcompass',section:'directory',mode:'reference',reconciled:true,
    checks:[{...check,key:'guide',label:'Guide reviewed',unit:'regions',url:'https://coolcode.ca/directory/doctorcompass/config.json',
      observed:['2026-12-08',13],baseline:['2026-12-08',13]}]};
  input.integrity.tools.push(row);
  input.integrity.expected_checks++;
  const data=integrityData(input,catalog);
  assert.equal(data.warnings.length,0);
  assert.equal(data.measured,2);
  assert.equal(data.rows.find(r=>r.id===row.id).tool.url,'/directory/doctorcompass/');
  assert.match(integritySummary(data,now).note,/tools and guides/);
  assert.equal(catalog.length,2);
  assert.match(integrityData(input,catalog.slice(1)).warnings.join(),/different tools/);
  row.id='unrelated';
  assert.equal(integrityData(input,catalog),null);
});

test('visitor tasks retained after a merger keep distinct results under their registered host',()=>{
  const input=visitorSample();
  const tools=catalog.map(t=>({...t,access:'browser'}));
  const section={id:'coaches',parent:'bus',title:'Coaches',url:'/bus/coaches/'};
  const second={id:'tram',parent:'bus',title:'Tram',url:'/bus/tram/'};
  input.visitor_checks.expected=3;
  input.visitor_checks.cases.coaches={task:'Check the fare',screens:{360:'task',1280:'pass'}};
  input.visitor_checks.cases.tram={task:'Check the departure',screens:{360:'pass',1280:'pass'}};
  const view=integrityData(input,tools,[...tools,section,second]);
  assert.equal(view.visitors.checks.size,3);
  assert.deepEqual(view.warnings,[]);
  assert.equal(view.rows.length,2);
  assert.equal(view.flagged.length,1);
  assert.equal(view.flagged[0].id,'bus');
  assert.equal(view.flagged[0].visitor.id,'coaches');
  assert.equal(view.flagged[0].tasks.length,3);
  assert.match(integritySummary(view,now).text,/Check the fare/);
  for(const broken of [[],[section,second,section],[{...section,url:'/different/'},second],
    [{...section,parent:'unknown',url:'/unknown/coaches/'},second]]){
    assert.match(integrityData(input,tools,broken).warnings.join(),/incomplete/);
  }
});

test('pre-merger integrity checks remain distinct until the next report',()=>{
  const input=visitorSample();
  const tools=catalog.map(t=>({...t,access:'browser'}));
  const section={id:'coaches',parent:'bus',title:'Coaches',url:'/bus/coaches/'};
  input.integrity.tools.push({id:'coaches',mode:'snapshot',checks:[{...check,key:'fare',
    issues:['Price change'],since:at,runs:1}]});
  input.integrity.expected_checks++;
  const view=integrityData(input,tools,[section]);
  assert.deepEqual(view.warnings,[]);
  assert.equal(view.rows.length,3);
  assert.equal(view.flagged[0].tool.url,'/bus/coaches/');
  assert.equal(view.flagged[0].verificationTool,tools.find(t=>t.id==='bus'));
  assert.equal(view.flagged[0].visitor,undefined);
  assert.match(integrityData(input,tools,[]).warnings.join(),/different tools/);
  input.integrity.tools.shift();
  input.integrity.expected_checks--;
  assert.match(integrityData(input,tools,[section]).warnings.join(),/different tools/);
});
