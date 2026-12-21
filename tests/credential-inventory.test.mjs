import test from 'node:test';
import assert from 'node:assert/strict';
import {readInventory,matchCheck} from '../admin/credential-inventory.mjs';
import {providerSummary} from '../admin/provider-health.mjs';

const now=Date.UTC(2026,11,19,13),at='2026-12-19T12:00:00Z';
const binding={name:'TEST_NAME',scope:'repository',service:'jsdyer/alpha',confirmed:true,review:'2027-02-01',facts:['Expiry unknown'],alerts:[],urgent:false};
const doc={schema:1,asOf:'2026-12-19',checkedAt:at,gaps:false,bindings:[binding]};
const read=bindings=>readInventory({...doc,bindings},now);
test('one check belongs to one location, even if another service uses the same name',()=>{
  const copy={...binding,service:'jsdyer/beta'};
  const rows=read([binding,copy,{...binding,scope:'environment:test'},
    {...binding,service:'coolcode-reference-api',scope:'worker'},
    {...binding,scope:'workflow-reference',confirmed:false},
    {...binding,scope:'vps',service:'example'}]).rows;
  const checks=[{key:'TEST_NAME',tool:'alpha',location:'github'},{key:'TEST_NAME',tool:'alpha',location:'reference'}];
  assert.deepEqual(rows.map(r=>matchCheck(r,checks)),[checks[0],undefined,undefined,checks[1],undefined,undefined]);
});
test('Pages production evidence stays separate from preview, Worker and repository checks',()=>{
  const project={...binding,service:'demo-pages',scope:'pages:production'};
  const pass={...project,facts:['Pages production check passed']};
  const [prod,preview,absent,failed]=read([pass,{...pass,scope:'pages:preview'},
    {...project,service:'untested'},{...project,service:'down',facts:['Pages production check failed']}]).rows;
  const checks=[{tool:'demo-pages',location:'github',key:binding.name}];
  assert.equal(prod.platform,'Cloudflare');
  assert.equal(preview.platform,'Cloudflare');
  assert.equal(matchCheck(prod,checks).display,'Passed at last check');
  assert.equal(matchCheck(prod,checks,true).display,'Check overdue');
  assert.equal(matchCheck(preview,checks),undefined);
  assert.equal(matchCheck(absent,checks),undefined);
  assert.equal(matchCheck(failed,checks,true).failed,true);
  assert.equal(matchCheck({...prod,confirmed:false},checks),undefined);
  for(const service of ['foo/../bar','jsdyer/alpha','alpha?x','p#view','..','-dash','alpha.abc'])
    assert.throws(()=>read([{...project,service}]));
  for(const scope of ['pages','pages:branch','pages:preview/test','pages:production:extra'])
    assert.throws(()=>read([{...project,scope}]));
});
test('invalid inventory data is rejected in full',()=>{
  for(const fields of [{saved:'2026-02-30'},{extra:'value'},{alerts:['<script>']},{service:'jsdyer/../other'},
    {scope:'workflow-reference'},{scope:'page'},{facts:1},{confirmed:0},{name:'a?x=2'}])
    assert.throws(()=>read([{...binding,...fields}]));
  assert.throws(()=>read([binding,binding]));
  assert.throws(()=>readInventory(doc,now-86400000));
  assert.throws(()=>readInventory({...doc,asOf:'2026-12-20'},now));
});
test('overdue, missing and urgent private reports are visible even when provider checks pass',()=>{
  const rows=[{key:'TEST_NAME',tool:'alpha',location:'github',status:'ok',checkedAt:at,hours:24}];
  const summary=inventory=>providerSummary({at,rows,inventory},now);
  assert.equal(summary({at,confirmed:2,alerts:0}).level,'quiet');
  assert.match(summary({at,confirmed:2,alerts:1}).warning,/inventory entries/);
  assert.equal(summary({at,urgent:true,alerts:1}).level,'urgent');
  assert.equal(summary({unavailable:true}).level,'review');
  assert.match(summary({at:'2026-12-17T11:59:59Z'}).warning,/overdue/);
  assert.equal(summary({at,gaps:true}).level,'review');
  const failure=summary({at,pagesFailed:1,alerts:1});
  assert.equal(failure.level,'urgent');
  assert.equal(failure.label,'1 failed');
  assert.match(failure.warning,/Pages production check failed/);
  assert.doesNotMatch(failure.text,/No credential failures/);
});

test('private report errors describe the request without exposing any response body',async()=>{
  const {inventoryFailure}=await import('../admin/credential-inventory.mjs');
  assert.match(inventoryFailure(401),/Sign in/);
  assert.match(inventoryFailure(403,true),/original token/);
  assert.match(inventoryFailure(404),/Contents read/);
  assert.match(inventoryFailure(429),/limit/);
  assert.match(inventoryFailure(502),/Retry later/);
  assert.match(inventoryFailure(200),/inventory checks/);
  assert.match(inventoryFailure(),/did not finish/);
});
