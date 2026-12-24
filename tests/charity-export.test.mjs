import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import {webcrypto, createHash} from 'node:crypto';

const reader='a'.repeat(64);
const hash=createHash('sha256').update(reader).digest('hex');
const file=readFileSync(new URL('../services/cloudflare-visitor/parcel-corporate-gateway.js',import.meta.url),'utf8');
function harness(fetch){
  const ctx=vm.createContext({fetch,crypto:webcrypto,encoder:new TextEncoder(),URL,Response,Uint8Array});
  vm.runInContext(file.replace(/const nfpReaderDigest = '[a-f0-9]{64}';/,"const nfpReaderDigest = '"+hash+"';"),ctx);
  return (name, options={}, env={ISED_CORPORATIONS_API_KEY:'source-only'})=>ctx.charityExport(
    new Request('https://example.org/exports/charityflows/'+name,{headers:{Authorization:'Bearer '+reader},...options}),env);
}
test('Private downloader rejects unsigned, browser, wrong-method and unlisted requests before reaching ISED',async()=>{
  let calls=0;
  const call=harness(()=>{calls++;throw Error()});
  for (const options of [{headers:{}},{headers:{Authorization:'Bearer '+reader,Origin:'https://coolcode.ca'}},
      {headers:{Authorization:'Bearer '+'b'.repeat(64)}},{method:'POST'}])
    assert.equal((await call('page/42',options)).status,403);
  assert.equal((await call('page/42?next=1')).status,403);
  assert.equal((await call('corporation/3?include=isc')).status,403);
  for (const path of ['unknown','page/-1','page/1000','page/x','page/2/data','corporation/0','updates/2026-01-01/1']) assert.equal((await call(path)).status,404);
  assert.equal((await call('page/42',{},{})).status,503);
  assert.equal(calls,0);
});
test('Request active federal nonprofit histories, with no client headers, redirects or source cookies',async()=>{
  const payload=new Uint8Array([31,139,8,13]);
  const upstream=[];
  const call=harness(async(url,o)=>{
    upstream.push([url,o]);
    return new Response(payload,{headers:{'Set-Cookie':'omit'}});
  });
  const data=await call('page/42');
  assert.deepEqual(new Uint8Array(await data.arrayBuffer()),payload);
  for(const [url,o] of upstream){
    assert.equal(url,'https://apigateway-passerelledapi.ised-isde.canada.ca/cc/api/v1/corporations?legislation=nfp&status=active&include=filings&pageSize=1000&page=42');
    assert.equal(o.headers.user_key,'source-only');
    assert.equal(o.redirect,'manual');
    assert.ok(!JSON.stringify(o).includes(reader));
  }
  assert.match(data.headers.get('Cache-Control'),/no-store/);
  assert.equal(data.headers.get('Set-Cookie'),null);
  for (const s of [302,429,503]){
    const bad=await harness(()=>new Response('omit',{status:s,headers:{Location:'https://example.org'}}))('page/42');
    assert.equal(bad.status,s===429?s:502);
    assert.equal(await bad.text(),'');
    assert.equal(bad.headers.get('Location'),null);
  }
});

test('Supplement only by a strict ID, never director or control queries',async()=>{
  const requests=[];
  const call=harness(async url=>{requests.push(url);return new Response('{}')});
  assert.equal((await call('corporation/18112112')).status,200);
  assert.deepEqual(requests,[
    'https://apigateway-passerelledapi.ised-isde.canada.ca/cc/api/v1/corporations/18112112?include=filings'
  ])
})
