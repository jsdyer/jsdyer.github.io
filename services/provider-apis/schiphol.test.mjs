import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

// The adapter shares worker globals in the assembled ES module. Isolate its token cache per test.
async function adapter(t) {
  const source = file=>readFileSync(new URL('./src/'+file+'.mjs',import.meta.url),'utf8');
  const script = source('common')+'\n'+source('schiphol')+'\nexport const route = schipholRoutes["/schiphol"];';
  const url = 'data:text/javascript;base64,'+Buffer.from(script).toString('base64')+'#'+encodeURIComponent(t.name);
  return (await import(url)).route;
}
const flight='KL1001',date='2026-12-19',input={flight,date};
const credentials=['test-client','example.secret+&'];
const token={token_type:'Bearer',access_token:'test-token-example-value',expires_in:1800};
const row={flightName:flight,flightDirection:'D',scheduleDate:date,scheduleDateTime:date+'T09:15:00.000+0100',
  route:{destinations:['LHR']},publicFlightState:{flightStates:['BRD']},gate:'D18',aircraftRegistration:'excluded'};
const gateway=(t,respond)=>{
  const calls=[];
  t.mock.method(globalThis,'fetch',async (url,options)=>{
    assert.equal(options.redirect,'manual');
    assert.equal(options.cache,'no-store');
    assert.equal(url.includes('secret'),false);
    const parsed=new URL(url);
    calls.push([parsed,options]);
    const result=respond(parsed,options);
    return result instanceof Response ? result : Response.json(result);
  });
  return calls;
};
const isToken=url=>url.hostname==='api.auth.schiphol.nl';

test('Flight requests need one flight and an Amsterdam calendar date',async t=>{
  const api=await adapter(t);
  t.mock.method(Date,'now',()=>Date.parse('2026-12-18T23:30Z'));
  assert.deepEqual(api.validate(input),input);
  assert.deepEqual(api.validate({flight:'U2123',date:'2026-12-21'}),{flight:'U2123',date:'2026-12-21'});
  for(const invalid of ['12345','*','KL1&bad','KL 123','KL12345','/','',undefined])
    assert.throws(()=>api.validate({flight:invalid,date}),/bad_request/);
  for(const invalid of ['2026-12-17','2026-12-22','2026-12-45','today',undefined])
    assert.throws(()=>api.validate({flight,date:invalid}),/bad_request/);
  assert.equal(api.restricted,true);
  assert.equal(api.noStore,true);
  assert.deepEqual(api.params,['flight','date']);
});
test('Public tier OAuth is reused, renewed early, and replaced on credential rotation',async t=>{
  const api=await adapter(t);
  let clock=Date.parse('2026-12-19T07:00Z');
  t.mock.method(Date,'now',()=>clock);
  const calls=gateway(t,url=>isToken(url)?token:{flights:[row]});
  const [a,b]=await Promise.all([api.load(input,credentials),api.load(input,credentials)]);
  assert.deepEqual(a,b);
  const posts=()=>calls.filter(([url])=>isToken(url));
  assert.equal(posts().length,1);
  assert.equal(posts()[0][0].href,'https://api.auth.schiphol.nl/oauth/token');
  assert.equal(posts()[0][1].method,'POST');
  const form=Object.fromEntries(new URLSearchParams(posts()[0][1].body));
  assert.deepEqual(form,{client_id:credentials[0],client_secret:credentials[1],audience:'https://api.schiphol.nl/public',grant_type:'client_credentials'});
  const [endpoint,options]=calls[1];
  assert.equal(endpoint.origin+endpoint.pathname,'https://api.schiphol.nl/public/public-flights/v4/flights');
  assert.equal(endpoint.searchParams.get('scheduleDate'),date);
  assert.equal(endpoint.searchParams.get('flightName'),flight);
  assert.equal(options.headers.Authorization,'Bearer '+token.access_token);
  assert.equal(a.results[0].scheduled,'2026-12-19T08:15:00.000Z');
  assert.equal(a.results[0].gate,'D18');
  assert.doesNotMatch(JSON.stringify(a),/excluded|secret|token|client/);
  clock+=1739999;await api.load(input,credentials);assert.equal(posts().length,1);
  clock+=1;await api.load(input,credentials);assert.equal(posts().length,2);
  await api.load(input,['test-client','replacement']);assert.equal(posts().length,3);
});
test('Authentication and quota errors remain separate from passenger input',async t=>{
  const api=await adapter(t);
  let status;
  gateway(t,()=>new Response('excluded',{status}));
  for(const [code,error] of [[400,'rejected'],[401,'rejected'],[403,'rejected'],[429,'quota'],[503,'upstream']]){
    status=code;
    await assert.rejects(api.load(input,credentials),err=>err.message===error);
  }
});
test('Arrivals, empty lists and health probes never return a board',async t=>{
  const api=await adapter(t);
  let answer={flights:[{...row,flightDirection:'A',estimatedLandingTime:date+'T10:00:00+01:00'}]};
  gateway(t,url=>isToken(url)?token:answer);
  const arriving=(await api.load(input,credentials)).results[0];
  assert.equal(arriving.arrival,true);
  assert.equal(arriving.expected,'2026-12-19T09:00:00.000Z');
  for(const bad of [{...row,flightName:'KL1002'},{...row,scheduleDate:'2026-12-20'},
    {...row,scheduleDateTime:date+'T09:10'}, {...row,publicFlightState:{flightStates:['bad']}}]){
    answer={flights:[bad]};
    await assert.rejects(api.load(input,credentials),/invalid/);
  }
  answer={flights:[]};
  assert.equal((await api.load(input,credentials)).results.length,0);
  answer=new Response(null,{status:204});
  assert.equal((await api.load(input,credentials)).results.length,0);
  answer={flights:[row]};
  assert.deepEqual(await api.load({date},credentials,true),{results:[{verified:true}]});
});
