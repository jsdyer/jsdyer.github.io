import test from 'node:test';
import assert from 'node:assert/strict';

const dayKey='coolcode:last-tool-day',tabKey='coolcode:tool-visit';
const start=Date.parse('2026-12-30T23:59:00Z');
let page=0;
function storage(){
  const values=new Map();
  return {values,getItem:key=>values.get(key)??null,setItem:(key,value)=>values.set(key,value)};
}

// Load the actual iframe module once per navigation. Intercept every POST.
function browser(t){
  t.mock.timers.enable({apis:['Date','setTimeout'],now:start});
  const local=storage(),tab=storage(),requests=[];
  globalThis.location={origin:'https://coolcode.ca'};
  t.after(()=>{delete globalThis.window;delete globalThis.location;});
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.ok(url.endsWith('/event'));
    assert.equal(options.referrerPolicy,'no-referrer');
    requests.push(JSON.parse(options.body));
    return {ok:true};
  });
  async function open(tool,options={}){
    const {nav='navigate',via='',navigator={},sessionStorage=tab,localStorage=local}=options;
    const parent={location,navigator,document:{referrer:via,querySelectorAll:()=>[]},
      performance:{getEntriesByType:()=>[{type:nav,name:location.origin+'/'+tool+'/?private#secret'}]},
      localStorage,sessionStorage,addEventListener(){}};
    globalThis.window={parent,top:parent,addEventListener(){}};
    await import('../metrics/bridge.mjs?page='+ ++page);
    const before=requests.length;
    for(let i=0;i<2;i++)window.countToolEvent?.({tool,type:'pageview'});
    const skipped=navigator.globalPrivacyControl===true||navigator.doNotTrack==='1';
    assert.equal(requests.length-before,skipped?0:1,'Only the existing pageview may be sent');
    return requests[before];
  }
  return {open,local,tab};
}

test('one UTC browser day across tabs, one second tool per tab with only the source bucket',async t=>{
  const {open,local,tab}=browser(t);
  const landing=await open('depotfinder',{via:'https://lite.duckduckgo.com/private?q=secret'});
  assert.deepEqual(landing,{tool:'depotfinder',type:'pageview',nav:'navigate',via:'duckduckgo.com',
    ai:'none',searchSource:'duckduckgo',visitDay:'first',journey:'start'});
  assert.deepEqual([...local.values],[[dayKey,'2026-12-30']]);
  const expires=start+1800000;
  assert.deepEqual(JSON.parse(tab.getItem(tabKey)),{tool:'depotfinder',expires,source:'duckduckgo'});
  const newTab=await open('whichbin',{sessionStorage:storage()});
  assert.equal(newTab.journey,'start');
  assert.ok(!('visitDay' in newTab));
  assert.ok(!('journey' in await open('depotfinder')));
  t.mock.timers.tick(60000);
  const second=await open('whichbin',{via:'https://coolcode.ca/depotfinder/?private'});
  assert.deepEqual(second,{tool:'whichbin',type:'pageview',nav:'navigate',via:'internal',
    visitDay:'return',journey:'second',journeySource:'duckduckgo'});
  assert.deepEqual([...local.values],[[dayKey,'2026-12-31']]);
  assert.deepEqual(JSON.parse(tab.getItem(tabKey)),{expires});
  assert.ok(!('journey' in await open('borderpulse')));
  t.mock.timers.tick(29*60000);
  assert.equal((await open('depotfinder')).journey,'start');
});

test('new search landings reset the tab and malformed local state cannot supply a source',async t=>{
  const {open,tab,local}=browser(t);
  local.setItem(dayKey,'2026-02-30');
  tab.setItem(tabKey,JSON.stringify({tool:'namewaves',source:'private',expires:start+9999}));
  const visit=await open('sunledger');
  assert.equal(visit.visitDay,'first');
  assert.equal(visit.journey,'start');
  for(const [host,source] of [['www.google.ca','google'],['news.google.com','googleOther'],['www.bing.com','bing']]){
    const landing=await open('tariffbench',{via:'https://'+host+'/private'});
    assert.equal(landing.journey,'start');
    assert.equal((await open('sunledger')).journeySource,source);
  }
  tab.setItem(tabKey,'bad JSON');
  local.setItem(dayKey,'2099-01-01');
  const reset=await open('borderpulse');
  assert.equal(reset.visitDay,'first');
  assert.equal(reset.journey,'start');
});

test('owner, automation, opt-outs, site pages and non-navigations leave both stores untouched',async t=>{
  const {open,local,tab}=browser(t);
  for(const tool of ['site','noticeguide','pwncheck-kanon'])await open(tool);
  for(const nav of ['reload','back_forward','unknown'])await open('namewaves',{nav});
  for(const navigator of [{webdriver:true},{doNotTrack:'1'},{globalPrivacyControl:true}])
    await open('namewaves',{navigator});
  assert.equal(local.values.size,0);
  local.setItem('coolcode:exclude-browser','1');
  assert.deepEqual(await open('namewaves'),{tool:'namewaves',type:'pageview',nav:'navigate',
    via:'unknown',ai:'none',ownerTraffic:true});
  assert.equal(tab.values.size,0);
  assert.equal(local.values.size,1);
});

test('blocked storage keeps the pageview and cannot invent counts for failed writes',async t=>{
  const {open}=browser(t);
  const deny=()=>{throw Error('blocked');};
  const plain={tool:'namewaves',type:'pageview',nav:'navigate',via:'unknown',ai:'none'};
  assert.deepEqual(await open('namewaves',{localStorage:{getItem:deny}}),plain);
  const blocked={getItem:()=>null,setItem:deny};
  assert.deepEqual(await open('namewaves',{localStorage:blocked,sessionStorage:blocked}),plain);
  assert.deepEqual(await open('namewaves',{sessionStorage:blocked}),{...plain,visitDay:'first'});
  assert.deepEqual(await open('namewaves',{localStorage:blocked}),{...plain,journey:'start'});
});
