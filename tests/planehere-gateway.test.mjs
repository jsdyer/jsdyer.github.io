import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';

const source = await readFile(new URL('../services/cloudflare-visitor/planehere-gateway.js',import.meta.url),'utf8');
const {phFetch,planehereQuery} = await import('data:text/javascript;base64,' +
  Buffer.from(source+'\nexport {phFetch,planehereQuery};').toString('base64'));
const query = planehereQuery(new URL('https://coolcode.ca/api/planehere/nearby?lat=44.6488&lon=-63.5752&radius=10'));
const db = {prepare:()=>({bind(){return this;}, async first(){return {hits:1};}, async run(){}})};

test('Plane Here uses a single canonical ADSB.lol point request at the rounded centre',async()=>{
  const calls = [];
  const now = Date.now();
  const result = await phFetch(query,{PLANEHERE_AUTH_MODE:'key',ADSBLOL_API_KEY:'stub'},db,now,async (url,options)=>{
    calls.push({url,options});
    return Response.json({now,msg:'No error',ac:[{hex:'ab1234',lat:44.62,lon:-63.58,seen_pos:1}]});
  });
  assert.equal(calls.length,1);
  assert.equal(calls[0].url,'https://api.adsb.lol/v2/point/44.6/-63.6/60');
  assert.equal(calls[0].options.redirect,'manual');
  assert.equal(calls[0].options.headers['x-api-key'],'stub');
  assert.deepEqual(result.data.query_centre,{lat:44.6,lon:-63.6});
  assert.equal(result.data.query_radius_nm,60);
  assert.equal(result.data.aircraft.length,1);
  assert.equal(result.data.source_at,new Date(now).toISOString());
});

test('provider errors and rate limits do not trigger a second lookup or a redirect',async()=>{
  for (const [status,code] of [[301,'source_redirect'],[401,'source_authentication'],[503,'source_unavailable'],[429,'source_wait']]) {
    let calls=0;
    await assert.rejects(phFetch(query,{PLANEHERE_AUTH_MODE:'anonymous'},db,Date.now(),async()=>{
      calls++;
      return new Response(null,{status,headers:{Location:'https://example.org','Retry-After':'270'}});
    }),error=>error.code===code && (status!==429 || error.retry===270));
    assert.equal(calls,1);
  }
});

test('Plane Here uses public access by default even if an old optional credential is bound',async()=>{
  const calls=[], now=Date.now();
  const result=await phFetch(query,{ADSBLOL_API_KEY:'old-stub'},db,now,async(url,options)=>{
    calls.push(options);
    return Response.json({now,msg:'No error',ac:[]});
  });
  assert.equal(calls.length,1);
  assert.equal(calls[0].headers['x-api-key'],undefined);
  assert.equal(result.data.access_mode,'anonymous');
});
