import assert from 'node:assert/strict';
import {test} from 'node:test';
import {verifyGuestWrite} from '../services/community/turnstile.mjs';

const env = {TURNSTILE_SECRET_KEY:'fixture-only', COMMUNITY_HOSTNAME:'example.test'};
const valid = {success:true, hostname:'example.test', action:'reply'};
const verify = request => verifyGuestWrite(env, 'reply', 'test-response', request);

test('accept only a positive result for the configured host and intended write', async () => {
  const result = await verify(async (url, init) => {
    assert.equal(url, 'https://challenges.cloudflare.com/turnstile/v0/siteverify');
    assert.equal(init.method, 'POST');
    assert.equal(init.redirect, 'error');
    assert.deepEqual(Object.fromEntries(init.body), {secret:'fixture-only', response:'test-response'});
    return Response.json(valid);
  });
  assert.deepEqual(result, {ok:true});
  for (const patch of [{success:false}, {success:'true'}, {hostname:'other.test'}, {action:'vote'}, {action:null}]) {
    assert.deepEqual(await verify(async () => Response.json({...valid,...patch})), {ok:false,status:403});
  }
});

test('reject missing settings, unknown writes and malformed submissions locally', async () => {
  let calls = 0;
  const count = async () => { calls++; return Response.json(valid); };
  for (const [config, action, token] of [[{},'reply','x'], [env,'read','x'], [env,'reply',' '],
    [env,'reply',null], [env,'reply','x'.repeat(2049)]]) {
    assert.equal((await verifyGuestWrite(config, action, token, count)).ok, false);
  }
  assert.equal(calls, 0);
});

test('outages and invalid responses leave the write closed and retryable', async () => {
  for (const request of [async () => { throw Error('offline'); }, async () => new Response('bad JSON'),
    async () => Response.json(valid,{status:503})]) {
    assert.deepEqual(await verify(request), {ok:false,status:503});
  }
});
