import test from 'node:test';
import assert from 'node:assert/strict';
import {compare,covering,historyURL} from '../connections/network-replies/model.mjs';

test('find the narrowest covering range including unsigned boundaries',()=>{
  const routes=[['255.0.0.0/8'],['255.255.255.0/24'],['::/0'],['255.255.255.255/32']];
  assert.equal(covering('255.255.255.255',routes),'255.255.255.255/32');
  assert.equal(covering('255.255.255.0',routes),'255.255.255.0/24');
  assert.equal(covering('254.1.2.3',routes),null);
  assert.equal(covering('256.1.2.3',routes),null);
});
test('count each eligible test once per ASN and reply, including unmatched prefixes',()=>{
  const a={asn:'AS1',ip:'192.0.2.1'}, b={asn:'AS2',ip:'192.0.2.2'};
  const run=hops=>({eligible:true,hops});
  const result=compare([run([a,a,b]),run([b]),run([{...a,asn:null}]),{eligible:false,hops:[a]}],
    [[1,'One'],[2,'Two']],{'1':[['192.0.2.0/24']]});
  assert.deepEqual([result.total,result.matched],[3,2]);
  assert.deepEqual(result.groups.map(g=>g.tests.length),[2,1]);
  assert.equal(result.groups[0].ips.get(b.ip).prefix,null);
  assert.equal(result.groups[1].ips.get(a.ip).tests.size,1);
});
test('select seven inclusive UTC dates across New Year',()=>{
  assert.equal(historyURL('192.0.2.0/24','2026-01-02T23:55:00Z'),
    '/routearchaeologist/#q=192.0.2.0%2F24&from=2025-12-27&to=2026-01-02&peers=10');
});
