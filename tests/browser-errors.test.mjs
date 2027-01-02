import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {runInNewContext} from 'node:vm';

const read = filename => readFileSync(new URL('../' + filename, import.meta.url), 'utf8');
const code = read('assets/tool-metrics.js').replace('/*COUNT_ROUTES*/null', JSON.stringify({
  sections:['about'], tools:['scorecard','pantryprices','datasetdiff','headlinevault','borderpulse'],
  merged:{'oldnews-oddities':'headlinevault'}, extra:{borderpulse:[['crossings/daily/','border-daily']]}
}));
const choice = 'coolcode:vps-diagnostics-consent';
const legacy = 'coolcode:diagnostics-consent';
const issue = {error:new TypeError('private value'), filename:'https://coolcode.ca/scorecard/app.mjs?q=secret', lineno:10, colno:2};
function page(path, {privacy = {}, consent = true, blocked, loading, delayed, embedded, restricted} = {}) {
  const handlers = {}, events = [], requests = [];
  const prefs = new Map([[legacy, 'enabled']]);
  if (consent) prefs.set(choice,'enabled');
  const window = {addEventListener(type, callback) { handlers[type] = callback; }};
  window.top = embedded ? {} : window;
  window.sessionStorage = {getItem(key) {
    if (restricted) throw new Error('Blocked');
    return prefs.get(key);
  }};
  const bridge = {countToolEvent(event) { events.push({...event}); }};
  const frame = {contentWindow:delayed ? null : bridge, addEventListener(type,cb){handlers[type] = cb;}};
  const document = {
    readyState:loading ? 'loading' : 'complete', blocked,
    addEventListener(type,cb) {handlers[type] = cb;},
    createElement:() => frame,
    body:{appendChild(el){assert.equal(el.src,'/metrics/bridge.html?v=direct-5'); assert.equal(el.referrerPolicy,'no-referrer');}},
    querySelector(selector) {return this.blocked && selector.includes('noindex') ? {} : null;}
  };
  runInNewContext(code, {window, document, navigator:privacy, Error, URL,
    location:new URL(path, 'https://coolcode.ca'), fetch(url) { requests.push(url); return Promise.resolve(); }});
  return {handlers, events, requests, prefs, document, window,
    ready() { document.readyState = 'interactive'; handlers.DOMContentLoaded(); },
    connect() { frame.contentWindow = bridge; handlers.load(); }};
}

test('a homepage forwarding a bookmark does not report a second view', () => {
  const {window, events} = page('/#workbench',{blocked:true});
  assert.equal(window.coolcodeCounterStarted, undefined);
  assert.deepEqual(events,[]);
});

test('only fixed coordinates reach the existing bridge, with no external sender', () => {
  const {handlers, events, requests} = page('/scorecard/?search=sensitive');
  handlers.error(issue);
  handlers.error(issue);
  assert.deepEqual(events, [
    {type:'pageview',tool:'scorecard'},
    {type:'browser-error',tool:'scorecard',kind:'TypeError',source:'app.mjs',line:10,column:2,via:'error'}
  ]);
  assert.deepEqual(requests,[]);
  assert.doesNotMatch(code, /sentry\.io/);
});

test('new opt-in works for tool subpages, merged tools, extra IDs and homepages', () => {
  for (const [path,tool] of [['/datasetdiff/','datasetdiff'], ['/headlinevault/daily/','headlinevault'],
    ['/headlinevault/oldnews-oddities/','oldnews-oddities'], ['/borderpulse/crossings/daily/','border-daily'],
    ['/','site'], ['/v1/','site']]) {
    const {handlers, events} = page(path);
    handlers.error({filename:'https://coolcode.ca'+path+'?hidden#private', lineno:5});
    handlers.error({filename:'https://coolcode.ca/assets/tool-metrics.js', lineno:1});
    assert.deepEqual(events.slice(1),[
      {type:'browser-error',tool,kind:'Error',source:'inline',line:5,column:0,via:'error'},
      {type:'browser-error',tool,kind:'Error',source:'tool-metrics.js',line:1,column:0,via:'error'}
    ]);
  }
});

test('no monitoring on private, excluded or unknown pages and no inherited permission from the former provider', () => {
  for (const path of ['/admin/', '/report/', '/about/', '/catalogue/', '/noticeguide/', '/pwncheck-kanon/',
    'https://elsewhere.example/scorecard/']) {
    assert.equal(page(path).handlers.error, undefined);
  }
  for (const opt of [{privacy:{globalPrivacyControl:true}}, {privacy:{doNotTrack:'1'}}, {consent:false},
    {blocked:true}, {restricted:true}, {embedded:true}]) {
    const {handlers, requests} = page('/scorecard/',opt);
    assert.equal(handlers.error,undefined);
    assert.equal(handlers.unhandledrejection,undefined);
    assert.deepEqual(requests,[]);
  }
  assert.deepEqual(page('/scorecard/',{restricted:true}).events, [{type:'pageview',tool:'scorecard'}]);
});

test('ignores non-code sources and invalid lines, normalizes arbitrary names and caps distinct issues at three', () => {
  const {handlers, events} = page('/scorecard/');
  for (const filename of ['https://example.com/scorecard/app.mjs', 'blob:https://coolcode.ca/local',
    'https://coolcode.ca/admin/app.js', 'https://coolcode.ca/scorecard/file.csv', 'https://coolcode.ca/pantryprices/app.js',
    'https://user@coolcode.ca/scorecard/app.mjs', 'file:///home/local/app.js', 'data:text/plain,private', 'https://[']) {
    handlers.error({...issue,filename});
  }
  for (const lineno of [0,-1,3.14,1e6+1,'2',NaN]) handlers.error({...issue,lineno});
  assert.equal(events.length,1);
  const unusual = {...issue,filename:'https://coolcode.ca/scorecard/confidential-name.js?secret',
    error:{name:'secret'}, colno:1000001};
  handlers.error(unusual);
  handlers.error(unusual);
  assert.deepEqual(events[1], {type:'browser-error',tool:'scorecard',kind:'Error',source:'other-module',line:10,column:0,via:'error'});
  for (let lineno = 1; lineno <= 8; lineno++) handlers.error({...issue,lineno});
  assert.equal(events.length,4);
  assert.doesNotMatch(JSON.stringify(events), /secret|confidential/);
});

test('unhandled rejections reduce stack frames to a single known location', () => {
  const {handlers, events} = page('/pantryprices/index.html');
  handlers.unhandledrejection({reason:'private text'});
  const problem = new Error('sensitive');
  problem.stack = 'Error: private\n    at secret (https://another.example/a.js:1:1)\n    at https://coolcode.ca/pantryprices/app.mjs:2:1';
  handlers.unhandledrejection({reason:problem});
  problem.stack = 'Error: private\n    at secret (https://coolcode.ca/pantryprices/coffee.mjs?x=secret:81:5)';
  handlers.unhandledrejection({reason:problem});
  problem.stack = 'secret@https://coolcode.ca/pantryprices/ui.mjs:92:2';
  handlers.unhandledrejection({reason:problem});
  assert.deepEqual(events.slice(1),[
    {type:'browser-error',tool:'pantryprices',kind:'Error',source:'other-module',line:81,column:5,via:'rejection'},
    {type:'browser-error',tool:'pantryprices',kind:'Error',source:'ui.mjs',line:92,column:2,via:'rejection'}
  ]);
});

test('buffers startup errors until the page is eligible and the bridge is ready, respecting revocation', () => {
  for (const change of ['none','revoke','gpc','dnt','redirect']) {
    const privacy = {};
    const p = page('/scorecard/',{loading:true,delayed:true,privacy});
    p.handlers.error(issue);
    assert.deepEqual(p.events,[]);
    if (change === 'redirect') p.document.blocked = true;
    p.ready();
    if (change === 'redirect') {
      assert.equal(p.window.coolcodeCounterStarted,undefined);
      continue;
    }
    if (change === 'revoke') p.prefs.delete(choice);
    if (change === 'gpc') privacy.globalPrivacyControl = true;
    if (change === 'dnt') p.window.doNotTrack = '1';
    p.connect();
    p.connect();
    assert.deepEqual(p.events.map(e=>e.type), change === 'none' ? ['pageview','browser-error'] : ['pageview']);
    p.prefs.delete(choice);
    p.handlers.error({...issue,lineno:999});
    assert.equal(p.events.at(-1).line === 999,false);
  }
});

test('About page starts off despite legacy preference and lets users revoke the new setting', () => {
  const prefs = new Map([[legacy,'enabled']]), navigator = {};
  const button = {addEventListener(type,callback) { this[type] = callback; }};
  const controls = {hidden:true}, status = {}, window = {addEventListener(type,callback) { this[type] = callback; }};
  const byId = {'diagnostics-change':button, 'diagnostics-status':status, 'diagnostics-controls':controls};
  runInNewContext(read('about/diagnostics.mjs'),{navigator, window, document:{getElementById:id=>byId[id]},
    sessionStorage:{getItem:key=>prefs.get(key),setItem:(k,v)=>prefs.set(k,v),removeItem:k=>prefs.delete(k)}});
  assert.equal(controls.hidden,false);
  assert.match(status.textContent,/Off/);
  button.click();
  assert.deepEqual(Array.from(prefs),[[choice,'enabled']]);
  assert.match(button.textContent,/Disable/);
  button.click();
  assert.equal(prefs.size,0);
  navigator.globalPrivacyControl = true;
  window.pageshow();
  assert.equal(button.disabled,true);
  button.click();
  assert.equal(prefs.size,0);
});
