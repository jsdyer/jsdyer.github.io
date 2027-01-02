import test from 'node:test';
import assert from 'node:assert/strict';
import {readSharing,readSharingDays,groupSharing} from '../admin/sharing-model.mjs';
import {providers} from '../admin/ai-referrals.mjs';

const start='2027-01-01',end='2027-01-02';
const arrival={service:'chatgpt',signal:'ref',country:'CA',tool:'test-tool',path:'/test-tool/records/201/',opens:4,eligible:3,actions:1};
const previous={day:start,from:start+'T00:00:00Z',until:end+'T00:00:00Z',rows:[],signals:[],total:1,other:1,
  aiSample:[{service:'chatgpt',country:'LB',path:'/processinghistory/records/lb/',views:1}]};
const current={day:end,from:end+'T00:00:00Z',until:end+'T14:00:00Z',total:3,other:0,
  rows:[{domain:'chatgpt.com',status:'domain',url:'',path:arrival.path,views:3}],signals:[],
  ai:[arrival,{...arrival,signal:'tag',opens:2,eligible:1,actions:1},
    {...arrival,signal:'both',tool:'site',path:'',opens:1,eligible:0,actions:0}],
  aiSample:[{...previous.aiSample[0],views:2}]};
const report={start,end,first:start,aiFirst:end,days:[current,previous]};

test('separate named source counts, small country samples, AI opens and action denominators',async()=>{
  const data=await readSharing(start,end,async()=>report);
  const [item]=groupSharing([['chatgpt.com',10]],data.days);
  const ai=item.ai;
  assert.deepEqual([item.views,item.loads,ai.views,ai.opens],[10,3,3,7]);
  assert.deepEqual([ai.ref,ai.tag,ai.both,ai.eligible,ai.actions],[4,2,1,4,2]);
  assert.deepEqual(ai.tools.map(t=>[t.id,t.opens,t.eligible,t.actions]),[['test-tool',6,4,2],['site',1,0,0]]);
  assert.deepEqual(ai.landings.map(p=>[p.country,p.path,p.views]),[['CA',arrival.path,6],['CA','',1]]);
  assert.deepEqual(ai.landings[0].days.map(r=>r.views),[6]);
  assert.deepEqual(ai.sample[0].days.map(r=>[r.views,r.partial]),[[2,true],[1,false]]);
  assert.equal(data.aiFirst,end);
  assert.equal(groupSharing([],data.days.slice(1))[0].ai.opens,0);
  assert.equal(groupSharing([],data.days.slice(1))[0].ai.views,1);
});

test('tag-only arrivals get assistant groups without inflating parent domain views',()=>{
  const ai=Object.keys(providers).map(service=>({...arrival,service,signal:'tag'}));
  const days=readSharingDays({...report,days:[{...previous,ai,aiSample:[]}]},start,end);
  const groups=groupSharing([['google.com',3],['microsoft.com',4]],days);
  assert.deepEqual(groups.filter(g=>g.ai).map(g=>g.domain).sort(),[
    'chat.deepseek.com','chat.mistral.ai','chatgpt.com','claude.ai','copilot.microsoft.com',
    'gemini.google.com','grok.com','perplexity.ai']);
  assert.ok(groups.filter(g=>g.ai).every(g=>g.views===null&&g.loads===0&&g.ai.tag===4));
  assert.equal(groups[0].ai,null);
});

test('invalid AI paths, categories, counts or service names cannot become dashboard links',()=>{
  const check=d=>readSharingDays({...report,days:[d]},start,end);
  for(const patch of [{path:'//other.org/'},{country:'ca'},{path:'/record/?x=y'},
      {service:'__proto__'},{service:'made-up'},{path:'/postmarkplaces/archive/#office=2'}]){
    assert.throws(()=>check({...current,ai:[{...arrival,...patch}]}));
    assert.throws(()=>check({...current,aiSample:[{...previous.aiSample[0],...patch}]}));
  }
  for(const patch of [{eligible:5},{actions:4},{actions:-1},{signal:'conflict'},{tool:'http://x.invalid/'}])
    assert.throws(()=>check({...current,ai:[{...arrival,...patch}]}));
  assert.throws(()=>check({...current,aiSample:[{...previous.aiSample[0],views:0}]}));
});

test('owner series failure survives a separate read, and ordinary referrals remain available',async()=>{
  const d=await readSharing(start,end,async()=>({...report,aiFirst:null,aiUnavailable:true,days:[previous]}));
  assert.equal(d.aiUnavailable,true);
  assert.equal(d.aiFirst,null);
  assert.equal(d.days[0].other,1);
});
