import test from 'node:test';
import assert from 'node:assert/strict';
import {balances} from '../admin/count-check.mjs';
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
    assert.equal(url,'https://coolcode-preview-counter.jeffdyer.workers.dev/total');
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
