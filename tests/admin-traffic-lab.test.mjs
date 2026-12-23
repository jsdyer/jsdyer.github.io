import assert from "node:assert/strict";
import test from "node:test";
import {concentration,reachPoints} from "../admin/traffic-lab.mjs";
import {toolTraffic} from "../admin/tool-traffic.mjs";

const active = [65,15,10,5,5].map((views,i)=>({title:"Tool "+i,views}));

test("the first crossing includes the boundary tool and honours a 100% target",()=>{
  assert.equal(concentration([],0),null);
  assert.equal(concentration(active,active.length),null);
  assert.equal(concentration(active,0,101),null);
  assert.equal(concentration(active,0,0),null);
  const model=concentration(active);
  assert.deepEqual(model.shares,[0,.65,.8,.9,.95,1]);
  assert.equal(model.cutoff,2);
  assert.equal(model.head,80);
  assert.equal(concentration(active,0,81).cutoff,3);
  assert.equal(concentration(active,0,100).cutoff,5);
  assert.equal(concentration(active,0,1).head,65);
});

test("removing leaders changes the denominator and never changes the original ranking",()=>{
  const before=structuredClone(active);
  const model=concentration(active,2,75);
  assert.equal(model.total,20);
  assert.equal(model.head,15);
  assert.equal(model.cutoff,2);
  assert.deepEqual(model.shares,[0,.5,.75,1]);
  assert.deepEqual(concentration(active,4).shares,[0,1]);
  assert.deepEqual(active,before);
});

test("the plot ranks only by measured views, handles incomplete counts and never adds IP estimates",()=>{
  const metrics={hours:48,
    tools:[{tool:"site",views:222},{tool:"a",views:101},{tool:"b",views:32},{tool:"c",views:31},{tool:"d",views:3}],
    reach:[{tool:"site",measured:222,estimate:1},{tool:"a",measured:2,estimate:2},
      {tool:"b",measured:32,estimate:3},{tool:"c",measured:31,estimate:null},{tool:"d",measured:3,estimate:4}]};
  const {active}=toolTraffic(metrics,new Map());
  assert.deepEqual(reachPoints(active).map(r=>r.id),["b","a"]);
  assert.deepEqual(reachPoints(active,true).map(r=>r.id),["b"]);
  assert.deepEqual(reachPoints([{measured:12,estimate:9,views:1}]),[]);
  assert.equal(concentration(active).total,167);
  assert.deepEqual(active.map(r=>r.id),["a","b","c","d"]);
});
