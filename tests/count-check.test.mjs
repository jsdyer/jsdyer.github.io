import test from 'node:test';
import assert from 'node:assert/strict';
import {balances,reviewBalances} from '../admin/count-check.mjs';
import {publicCount} from '../assets/page-count.mjs';

test('an exact split, daily trend and independent remainder must agree', () => {
  const lifetime={tools:12,site:6,views:18,outside:10};
  const m={lifetime,tools:[{views:3},{views:5}],daily:[{views:8}],totalViews:8};
  assert.ok(balances(m));
  for (const bad of [{outside:11},{tools:11},{site:8},{views:20}])
    assert.equal(balances({...m,lifetime:{...lifetime,...bad}}),false);
  assert.equal(balances({...m,daily:[{views:7}]}),false);
  assert.equal(balances({...m,totalViews:7}),false);
  assert.ok(balances({...m,hours:1,intervals:[{views:8}],lifetime:{...lifetime,outside:null}}));
});

test('both displays read only a valid anonymous public snapshot',async t=>{
  const good={first:'2026-11-19',last:'2026-12-01',views:56};
  let row=good;
  t.mock.method(globalThis,'fetch',async (url, options)=>{
    assert.ok(url==='https://intake.coolcode.ca/total'||(!row&&url.includes('coolcode-preview-counter.')));
    assert.equal(options.credentials,'omit');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.equal(options.redirect,'error');
    assert.equal(options.headers,undefined);
    return row ? Response.json(row) : new Response('',{status:503});
  });
  assert.equal((await publicCount()).views,56);
  for(row of [null,{...good,views:-1},{...good,first:'2026-02-30'},{...good,last:'1999-01-01'}])
    await assert.rejects(publicCount());
});

test('old readers keep their fields and an absent or invalid filtered total cannot become a view',async t=>{
  const raw={first:'2026-11-19',last:'2026-12-24',views:200};
  const filtered={first:'2026-12-24',last:'2026-12-24',views:0};
  let data=raw;
  t.mock.method(globalThis,'fetch',async()=>Response.json(data));
  assert.equal((await publicCount()).filtered,null);
  data={...raw,filtered:{...filtered,extra:'ignore'}};
  assert.deepEqual((await publicCount()).filtered,filtered);
  for(const bad of [{views:201},{views:-1},{views:'0'},{first:'2026-11-01'},{last:'2027-01-01'},{last:'2026-11-31'}]){
    data={...raw,filtered:{...filtered,...bad}};
    const r=await publicCount();
    assert.equal(r.views,200);
    assert.equal(r.filtered,null);
  }
});

test('opens have independent coverage and never fall back to pageview totals',async t=>{
  const raw={first:'2026-11-19',last:'2026-12-25',views:500};
  const filtered={first:'2026-12-24',last:'2026-12-25',views:75};
  const opens={first:'2026-12-25',last:'2026-12-25',views:42,checked:'2026-12-25T15:00:00.000Z'};
  let data={...raw,filtered};
  t.mock.method(globalThis,'fetch',async()=>Response.json(data));
  assert.equal((await publicCount()).opens,null);
  data.opens={...opens,extra:'ignored'};
  assert.deepEqual((await publicCount()).opens,opens);
  data.opens={...opens,views:0};
  assert.equal((await publicCount()).opens.views,0);
  for (const bad of [{views:76},{views:-1},{views:'1'},{first:'2026-12-23'},{last:'2026-12-32'},
    {checked:undefined},{checked:null},{checked:'2026-12-24T12:00:00.000Z'},{checked:'2026-12-32T12:00:00.000Z'},
    {checked:'2026-12-25T24:00:00.000Z'},{checked:'2026-12-25T12:00Z'}]){
    data.opens={...opens,...bad};
    const result=await publicCount();
    assert.equal(result.opens,null);
    assert.deepEqual(result.filtered,filtered);
  }
  data={...raw,opens};
  assert.deepEqual((await publicCount()).opens,opens);
  data.opens={...opens,views:501};
  assert.equal((await publicCount()).opens,null);
});

test('the Admin calculation uses one review and every category of exclusions exactly once',()=>{
  const review={eligible:360,toolShort:40,toolDistributed:100,siteShort:20,siteDistributed:80,
    kept:120,checked:'2026-12-25T15:00:00.000Z'};
  assert.equal(reviewBalances(review),true);
  assert.equal(reviewBalances({...review,siteDistributed:200,kept:0}),true);
  for (const field of ['eligible','toolShort','toolDistributed','siteShort','siteDistributed','kept']) {
    assert.equal(reviewBalances({...review,[field]:review[field]+1}),false);
  }
  for (const bad of [null,{}, {...review,siteShort:-1,kept:141},{...review,checked:undefined},
    {...review,checked:'2026-11-31T15:00:00.000Z'}])assert.equal(reviewBalances(bad),false);
});
