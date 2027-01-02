import {test} from 'node:test';
import assert from 'node:assert/strict';
import {groupSharing,publicLink,readSharing,readSharingDays} from '../admin/sharing-model.mjs';

const start='2026-12-31',end='2027-01-02';
const day={day:start,from:start+'T00:00:00Z',until:'2027-01-01T00:00:00Z',total:10,other:1,
  rows:[
    {domain:'a.example',url:'',status:'domain',path:'/postmarkplaces/archive/',views:6},
    {domain:'a.example',url:'',status:'withheld',path:'',views:1},
    {domain:'github.com',url:'https://github.com/jsdyer/postmarkplaces',status:'path',path:'/postmarkplaces/',views:2}
  ],
  signals:['spike','new'].map(kind=>({domain:'a.example',views:7,baseline:0,days:5,kind})),
  records:[{domain:'a.example',path:'/postmarkplaces/archive/#office=11370',views:3}]};
const missing={day:end,from:end+'T00:00:00Z',until:end+'T14:00:00Z',total:0,other:0,missing:true,
  rows:[],signals:[],records:[{domain:'site.example',path:'/postmarkplaces/archive/#office=20331',views:6}]};
const report={start,end,first:start,days:[missing,day]};

test('counter, sample and office totals remain distinct under each domain',()=>{
  const days=readSharingDays(report,start,end);
  const rows=groupSharing([['a.example',12],['b.example',8]],days);
  assert.deepEqual(rows.map(g=>[g.domain,g.views,g.loads]),[
    ['a.example',12,7],['b.example',8,0],['github.com',null,2],['site.example',null,0]]);
  assert.deepEqual(rows[0].routes.map(r=>[r.status,r.path]),[
    ['domain','/postmarkplaces/archive/'],['withheld','']]);
  assert.deepEqual(rows[0].signals.map(s=>s.kind),['spike','new']);
  assert.equal(rows[0].records[0].views,3);
  assert.equal(rows[3].records[0].views,6);
  assert.equal(rows[3].records[0].days[0].partial,true);
  assert.equal(days[0].missing,true);
  assert.equal(days[1].partial,false);
});
test('partial first dates stay partial, route totals retain their own daily counts',()=>{
  const d={...day,day:'2027-01-01',from:'2027-01-01T07:00:00Z',until:'2027-01-02T00:00:00Z'};
  const days=readSharingDays({...report,days:[d,day]},start,end);
  assert.equal(days[0].partial,true);
  const [item]=groupSharing([],days);
  assert.equal(item.loads,14);
  assert.equal(item.routes[0].views,12);
  assert.equal(item.routes[0].days.length,2);
  assert.equal(item.records[0].views,6);
});
test('do not render unsafe links, inconsistent groups or suppressed sites',()=>{
  for(const value of ['javascript:alert(1)','//a.example/x','/a/../b','/news/?x=private',
    '/news/#anything','/postmarkplaces/archive/#office=29405'])assert.equal(publicLink(value),'');
  for(const value of ['https://a.example/','https://a.example.invalid/posts/x',
    'https://name@a.example/news','https://a.example/posts/x?token=123','https://a.example/posts/x#hash'])
    assert.equal(publicLink(value,'a.example'),'');
  assert.equal(publicLink('https://www.a.example/news','a.example'),'https://www.a.example/news');
  for(const patch of [{total:0},{missing:true},{rows:[{...day.rows[0],views:2}],signals:[],total:3},
      {records:[{...day.records[0],views:2}]},{records:[{...day.records[0],path:'/wrong/'}]},
      {signals:[{...day.signals[0],days:2}]},{day:'2027-01-03'}]){
    assert.throws(()=>readSharingDays({...report,days:[{...day,...patch}]},start,end));
  }
});
test('long windows use bounded non-overlapping reads until the stored start',async()=>{
  const calls=[];
  const data=await readSharing('2026-01-02',end,async path=>{
    const {start,end}=Object.fromEntries(new URL(path,'https://example.org').searchParams);
    calls.push([start,end]);
    return {start,end,first:'2026-09-25',days:[]};
  });
  assert.equal(data.first,'2026-09-25');
  assert.deepEqual(calls,[['2026-10-02',end],['2026-07-01','2026-10-01']]);
});
