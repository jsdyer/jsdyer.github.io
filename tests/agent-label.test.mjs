import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const source=readFileSync(new URL('../services/cloudflare-visitor/agent-label.js',import.meta.url),'utf8');
const {agentLabel}=await import('data:text/javascript;base64,'+
  Buffer.from(source+'\nexport {agentLabel}').toString('base64'));
const label=agent=>agentLabel(new Request('https://example.org/',
  {headers:agent===undefined?{}:{'User-Agent':agent}}));

test('prefers the declared software over browser compatibility tokens',()=>{
  for(const [agent,result] of [
    ['Mozilla/5.0 Chrome/159.0.0.0 Safari/537.36','Chrome/159'],
    ['Mozilla/5.0 Chrome/158.2 Safari/537.36 Edg/154.1','Edge/154'],
    ['Mozilla/5.0 AppleWebKit/605.1 Version/26.1 Mobile/15E148 Safari/605.1.15','Safari/26'],
    ['Mozilla/5.0 Safari/605.1.15','Safari'],
    ['Mozilla/5.0 FxiOS/131.42 Mobile Safari/605.1','Firefox/131'],
    ['Mozilla/5.0 AppleWebKit/537.36 HeadlessChrome/128.0.1.2 Safari/537.36','HeadlessChrome/128'],
    ['Chrome/128.2 Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)','Googlebot/2'],
    ['Mozilla/5.0 (compatible; OAI-SearchBot/1.3; +https://example.org/Googlebot/2.1)','OAI-SearchBot/1'],
    ['python-requests/2.31.1 (compatible; ChatGPT-User/1.0)','ChatGPT-User/1'],
    ['python-requests/2.31.1','python-requests/2'],
    ['Mozilla/5.0 (compatible; AhrefsSiteAudit/6.1; +https://example.org/)','AhrefsSiteAudit/6'],
    ['Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)','Slackbot-LinkExpanding/1'],
    ['facebookexternalhit/1.1 (+https://example.org/)','facebookexternalhit/1'],
    ['meta-externalagent/1.1 (+https://example.org/)','meta-externalagent/1'],
    ['chrome/155.1 METa-ExternalFetcher/1.4','meta-externalfetcher/1'],
    ['Mozilla/5.0 (compatible; bingbot/2.0; +http://example.org/)','Bingbot/2']
  ])assert.equal(label(agent),result,agent);
});

test('returns only fixed labels and a bounded major version, even for arbitrary headers',()=>{
  assert.equal(label(),'Unknown');
  assert.equal(label('   '),'Unknown');
  for(const value of ['client-42','secret@example.org','https://example.org/Googlebot/12',
    'mailto:abc@example.org?agent=Chrome/159','foo/Googlebot/2.4',
    'http://example.org/test;Chrome/159;Slackbot','fakeChrome/120','private'.repeat(200)+' Googlebot/2'])
    assert.equal(label(value),'Other');
  for(const value of ['1234567','00113','93.1-beta','8.44-192.0.2.1','abc','159?token=secret','123.1.1.xyz'])
    assert.equal(label('Chrome/'+value),'Chrome');
  assert.equal(label('GOOGLEBOT/2.33333 (192.0.2.1 user@example.org internal-key)'),'Googlebot/2');
  assert.equal(label('Firefox/132.11 +https://example.org/(Googlebot/5);name=token'),'Firefox/132');
  assert.equal(label('curl/8.4.0 (private contact: x@example.org)'),'curl/8');
});
