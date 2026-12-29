import assert from 'node:assert/strict';
import {test} from 'node:test';
import {gzipSync} from 'node:zlib';
import {loadInspections,readInspections,matches,inspectionFreshness} from '../admin/url-inspection.mjs';

const first='2027-01-03T10:00:00Z',now='2027-01-09T11:00:00Z';
const report=()=>({
  schema:1,property:'sc-domain:coolcode.ca',generated_at:now,inventory_at:now,
  quota:{date:'2027-01-09',limit:2000,used:51,reserve:100},
  pages:[
    ['/kept/',true,first,'PASS','Indexed',null,null,null,null,'self',now,'API error'],
    ['/nightfinder/',true,now,'NEUTRAL','Crawled',null,null,null,null,null,now,null],
    ['/new/',true,...Array(10).fill(null)],
    ['/failed/',true,...Array(8).fill(null),now,'Inconclusive verdict'],
    ['/gone/',false,first,'PASS','Indexed',null,null,null,null,'self',first,null],
  ],
  changes:[
    ['/nightfinder/',first,now,'PASS','NEUTRAL','Crawled'],
    ['/kept/',first,now,'FAIL','PASS','Indexed'],
  ],
  days:[['2027-01-09',2,1,2,4,1,1,2]]
});

test('sitemap scope, unknowns, errors and genuine transitions stay distinct',()=>{
  const data=readInspections(report());
  assert.deepEqual(data.counts,{all:4,indexed:1,excluded:1,pending:2});
  const paths=(mode,query='')=>matches(data,mode,query).map(row=>row[0]);
  assert.deepEqual(paths('indexed'),['/kept/']);
  assert.deepEqual(paths('all','HTTPS://coolcode.ca/NIGHTFINDER/?test#ignored'),['/nightfinder/']);
  assert.deepEqual(paths('excluded','crawled'),['/nightfinder/']);
  assert.deepEqual(paths('all','https://coolcode.ca/'),[]);
  assert.deepEqual(paths('all','night finder'),['/nightfinder/']);
  assert.deepEqual(paths('error'),['/failed/','/kept/']);
  assert.deepEqual(paths('retired'),['/gone/']);
  assert.deepEqual(paths('changes','kept'),['/kept/']);
  assert.deepEqual(paths('gained'),['/kept/']);
  assert.deepEqual(paths('dropped'),['/nightfinder/']);
});
test('malformed archives and false transitions fail closed',()=>{
  for(const corrupt of [
    data=>data.pages.push(data.pages[0]),
    data=>data.pages[0][0]='//example.org/',
    data=>data.pages[0][3]='UNKNOWN',
    data=>data.changes[0][3]='FAIL',
    data=>data.days[0][3]=12,
    data=>data.property='sc-domain:other.example',
    data=>data.quota.limit=0,
  ]){
    const data=report();
    corrupt(data);
    assert.throws(()=>readInspections(data),/Invalid inspection archive/);
  }
});
test('inventory updates and unsuccessful retries cannot advance the last confirmed verdict',()=>{
  const data=report();
  data.generated_at=data.inventory_at='2027-01-12T23:29:00Z';
  data.pages[3][10]='2027-01-12T18:10:00Z';
  data.pages.reverse();
  const archive=readInspections(data);
  assert.equal(archive.latestVerdict,now);
  assert.equal(archive.latestAttempt,'2027-01-12T18:10:00Z');
  const status=inspectionFreshness(archive,Date.parse(data.generated_at));
  assert.equal(status.text,'Latest verdict 2027-01-09 11:00 UTC · Last attempt 2027-01-12 18:10 UTC');
  assert.equal(status.warnings.length,1);
  assert.match(status.warnings[0],/verdict.*48 hours/);
  const both=inspectionFreshness(archive,Date.parse(data.generated_at)+49*3600000);
  assert.equal(both.warnings.length,2);
});
test('inventory freshness is independent of verdicts and an empty archive never reports a successful inspection',()=>{
  const data=report();
  data.inventory_at=first;
  const status=inspectionFreshness(readInspections(data),Date.parse(now)+48*3600000);
  assert.equal(status.text,'Latest verdict 2027-01-09 11:00 UTC');
  assert.deepEqual(status.warnings,['Check the inventory refresh.']);
  const empty=readInspections({...report(),pages:[['/new/',true,...Array(10).fill(null)]],days:[],changes:[]});
  assert.equal(empty.latestVerdict,null);
  assert.equal(empty.latestAttempt,null);
  assert.match(inspectionFreshness(empty,Date.parse(now)).text,/No saved inspection verdict/);
});
test('private GitHub fetch handles raw gzip or a transparently decoded response',async()=>{
  const session={token:'fixture',signal:new AbortController().signal};
  const json=JSON.stringify(report());
  for (const body of [json,gzipSync(json)]){
    const data=await loadInspections(session,async(url,opts)=>{
      assert.equal(url,'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/url-inspection.json.gz?ref=main');
      assert.equal(opts.headers.Authorization,'Bearer fixture');
      assert.equal(opts.headers.Accept,'application/vnd.github.raw+json');
      assert.equal(opts.credentials,'omit');
      assert.equal(opts.cache,'no-store');
      assert.equal(opts.redirect,'error');
      assert.equal(opts.referrerPolicy,'no-referrer');
      return new Response(body);
    });
    assert.equal(data.counts.all,4);
  }
  await assert.rejects(loadInspections(session,async()=>new Response('',{status:401})),{status:401});
});
