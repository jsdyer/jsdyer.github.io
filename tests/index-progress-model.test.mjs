import test from 'node:test';
import assert from 'node:assert/strict';
import {progressModel} from '../admin/index-progress-model.mjs';

const catalog=[{id:'alpha',access:'browser'},{id:'beta',access:'browser',url:'/alias/'},
  {id:'setup',access:'install'}];
const date=n=>'2027-04-'+String(n).padStart(2,'0');
const at=(n,h=0)=>date(n)+'T'+String(h).padStart(2,'0')+':00:00Z';
const hour=3600000,range={start:date(2),end:date(5)};
function snapshot(journeys=[],checks=[],retired=[]){
  const paths=new Set(journeys.map(r=>r[0]));
  return {generated_at:at(7),pages:[...paths].map(path=>[path,!retired.includes(path)]),
    progress:{schema:1,journeys,checks}};
}

test('each transition uses its destination UTC date and preserves earlier stage times',()=>{
  const data=snapshot([
    ['/alpha/a/',at(1,23),date(2)+'T01:00:00.123456789Z',at(3),'google',at(3)],
    ['/alpha/b/',at(2),null,at(3),null,at(3)],
    ['/alpha/c/',null,at(3),at(4),'check',at(4)],
    ['/alpha/d/',at(3),at(4),null,'check',null],
  ],[[date(3),'/alpha/',4,2],[date(4),'/alpha/',2,2]]);
  const original=JSON.stringify(data);
  const {days,totals}=progressModel(data,catalog,range);
  assert.deepEqual(days.map(r=>[r.day,r.checked,r.rechecked,r.dc,r.ci,r.di,r.full,r.direct]),[
    [date(5),0,0,0,0,0,0,0],
    [date(4),2,2,1,1,0,0,0],
    [date(3),4,2,0,1,2,1,1],
    [date(2),0,0,1,0,0,0,0],
  ]);
  assert.equal(days[3].dcMs,2*hour+123);
  assert.equal(days[2].ciMs,23*hour-123);
  assert.equal(days[2].diMs,24.5*hour);
  assert.equal(days[0].diMs,null);
  assert.deepEqual(totals,{checked:6,rechecked:4,waitingD:0,waitingC:1,dc:2,ci:2,di:2,
    full:1,direct:1,dcMs:13*hour+61.5,ciMs:23.5*hour-61.5,diMs:24.5*hour});
  assert.equal(JSON.stringify(data),original);
});

test('range medians pool observations and repeated paths count once per step per day',()=>{
  const path='/alpha/';
  const data=snapshot([
    [path,at(3),at(3,2),at(3,3),'google',at(3,3)],
    [path,at(2,4),at(2,6),at(2,9),'google',at(2,9)],
    [path,at(2),null,at(2,1),null,at(2,1)],
    ['/alpha/item/',at(1),at(2),at(2,12),'check',at(2,12)],
  ]);
  const {totals,days}=progressModel(data,catalog,range);
  assert.equal(totals.di,3);
  assert.equal(totals.dc,3);
  assert.equal(totals.ci,3);
  assert.equal(totals.full,2);
  assert.equal(totals.direct,1);
  assert.equal(totals.diMs,3*hour);
  assert.equal(days[3].diMs,18.5*hour);
  assert.equal(days[2].diMs,3*hour);
});

test('open queues ignore date filters, retired paths keep their history, interruptions stop the clock',()=>{
  const data=snapshot([
    ['/alpha/',at(1),null,null,null,null],
    ['/alias/',at(1),at(1,2),null,'check',null],
    ['/alpha/old/',at(1),at(3),null,'check',null],
    ['/alias/closed/',at(1),null,null,null,at(2)],
    ['/alpha/expired/',at(1),null,null,null,at(1,8)],
  ],[],['/alpha/old/']);
  const {totals,journeys}=progressModel(data,catalog,range);
  assert.deepEqual(journeys.map(j=>[j.path,j.active]),[
    ['/alpha/',true],['/alias/',true],['/alpha/old/',false],['/alias/closed/',true],
  ]);
  assert.equal(totals.waitingD,1);
  assert.equal(totals.waitingC,1);
  assert.equal(totals.dc,1);
  assert.equal(totals.di,0);
});

test('the tool filter preserves comparisons, exact browser directories and site fallback',()=>{
  const data=snapshot([
    ['/alias/item/',at(2),at(3),at(4),'google',at(4)],
    ['/alpha/',at(2),null,null,null,null],
    ['/alphabet/',at(2),null,null,null,null],
    ['/setup/',at(2),null,null,null,null],
    ['/leaf.html',at(2),null,null,null,null],
    ['/',at(2),null,null,null,null],
    ['/another/',at(3),null,null,null,null],
  ],[[date(2),'/alias/',1,0],[date(2),'/alpha/',1,0],[date(2),'/alphabet/',1,0],
    [date(2),'/setup/',1,0],[date(2),'/',2,0],[date(3),'/another/',1,0],
    [date(4),'/alias/',1,1],[date(6),'/alpha/',3,1]]);
  const extended=[...catalog,{id:'another',access:'browser'}];
  const all=progressModel(data,extended,range);
  assert.equal(all.totals.checked,8);
  assert.equal(all.tools.length,4);
  assert.equal(all.tools.find(r=>r.tool==='site').checked,4);
  assert.equal(all.tools.find(r=>r.tool==='site').waitingD,4);
  const one=progressModel(data,extended,{...range,tool:'beta'});
  assert.deepEqual(one.tools,all.tools);
  assert.equal(one.totals.checked,2);
  assert.equal(one.totals.waitingD,0);
  assert.equal(one.days.at(-1).checked,1);
  assert.deepEqual(one.journeys,[{path:'/alias/item/',tool:'beta',active:true,
    discovered:at(2),crawled:at(3),indexed:at(4),source:'google',closed:at(4)}]);
});

test('older snapshots remain readable, malformed or overlapping progress cannot look like zeroes',()=>{
  assert.equal(progressModel({},catalog,range),null);
  const good=snapshot([['/alpha/',at(1),at(2),at(3),'check',at(3)]],[[date(2),'/alpha/',1,1]]);
  for(const mutate of [
    p=>p.schema=2,p=>p.checks.push(p.checks[0]),p=>p.checks[0][3]=2,p=>p.checks[0][2]=1.2,
    p=>p.checks[0][0]='2027-02-30',p=>p.checks[0][1]='/alpha/path/',
    p=>p.journeys[0][0]='//invalid',p=>p.journeys[0][1]=at(3),
    p=>p.journeys[0][2]=at(4),p=>p.journeys[0][2]='invalid',
    p=>p.journeys[0][3]=at(4),p=>p.journeys[0][4]='guess',p=>p.journeys[0][5]=null,
    p=>p.journeys[0][2]=null,p=>p.journeys[0].splice(1,2,null,null),
    p=>p.journeys.push(['/alpha/',at(2),null,null,null,null]),
    p=>p.journeys.push(['/alpha/',at(9),null,null,null,null]),
  ]){
    const data=structuredClone(good);
    mutate(data.progress);
    assert.throws(()=>progressModel(data,catalog,range),/inconsistent/,String(mutate));
  }
  assert.throws(()=>progressModel(good,catalog,{...range,end:date(1)}));
});
