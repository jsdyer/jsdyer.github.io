import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import '../metrics/ai-landing.mjs';
import '../assets/activity-tracker.mjs';
import '../assets/activity-commercial.mjs';

const origin='https://coolcode.ca', endpoint='https://api.coolcode.ca/share-ai';
const receipt='ab90'.repeat(18);
const settle=()=>new Promise(resolve=>setImmediate(resolve));
let serial=0;

// Replay the actual bridge with both the one-shot and feature-based observers.
// All requests stay in memory, including the six-tool registry request.
function browser(t) {
  globalThis.location={origin};
  t.mock.timers.enable({apis:['Date','setTimeout'],now:Date.parse('2027-01-02T23:55Z')});
  t.after(()=>{delete globalThis.window;delete globalThis.location;});
  let requests,reply;
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    if(url==='../assets/activity-commercial.json')
      return Response.json(JSON.parse(readFileSync(new URL(url,import.meta.url),'utf8')));
    const data=JSON.parse(options.body);
    requests.push({url,data,options});
    return reply(url,data);
  });
  return async({tool='namewaves',ref='chatgpt.com',nav='navigate',tag='',path='/namewaves/',
    navigator={},owner=false,flags={},blocked=false,controls=true,initial=origin+path+'?secret=private'+tag+'#hidden',
    ok=true,token=receipt,arrived,view}={})=>{
    requests=[];
    reply=(url,data)=>url===endpoint?(arrived??{ok:true,headers:new Headers({'X-CoolCode-AI':token})}):
      data.type==='pageview'&&view?view:{ok};
    const handlers={};
    const addEventListener=(type,fn,{signal})=>{if(type==='click')handlers[type]=event=>!signal.aborted&&fn(event);};
    const doc={visibilityState:'visible',referrer:ref?'https://'+ref+'/chat/hidden?secret':'',
      addEventListener,querySelectorAll:()=>controls?[{closest:()=>null}]:[]};
    const parent={location:new URL(origin+'/'+tool+'/changed/'),navigator,document:doc,owner,addEventListener,
      performance:{getEntriesByType:()=>[{type:nav,name:initial}]},
      localStorage:{getItem(key){if(blocked)throw Error('blocked');return key==='coolcode:exclude-browser'&&parent.owner?'1':flags[key]??null;}}};
    globalThis.window={parent,top:parent,addEventListener(){}};
    await import('../metrics/bridge.mjs?ai-test='+ ++serial);
    for(let i=0;i<2;i++)window.countToolEvent?.({type:'pageview',tool});
    await settle();
    const target={ownerDocument:doc,closest:selector=>selector.startsWith('main,')||selector.includes('button')?target:null,
      matches:selector=>selector==='#try-example'};
    return {requests,parent,ai:()=>requests.filter(r=>r.url===endpoint).map(r=>r.data),async click(isTrusted=true){
      handlers.click?.({isTrusted,type:'click',target});
      await settle();
    }};
  };
}

test('each assistant is classified by the original navigation and optional public route only',async t=>{
  const open=browser(t);
  for(const [ref,service] of [['chat.openai.com','chatgpt'],['claude.ai','claude'],['www.perplexity.ai','perplexity'],
    ['gemini.google.com','gemini'],['copilot.microsoft.com','copilot'],['grok.com','grok'],
    ['chat.deepseek.com','deepseek'],['chat.mistral.ai','mistral']]){
    for(const signal of ['ref','both','tag']){
      const {requests,ai}=await open({ref:signal==='tag'?'':ref,tag:signal==='ref'?'':'&utm_source='+service});
      assert.deepEqual(ai(),[{tool:'namewaves',service,signal,path:'/namewaves/',eligible:true}]);
      assert.equal(requests.length,2);
      assert.equal(requests[0].data.ai,service+':'+signal);
      assert.equal(requests[0].data.path,undefined);
      assert.doesNotMatch(JSON.stringify(requests),/private|hidden|secret|changed|utm_source/);
      const {options}=requests[1];
      assert.deepEqual({...options,body:null},{method:'POST',headers:{'Content-Type':'text/plain'},credentials:'omit',
        referrerPolicy:'no-referrer',redirect:'error',keepalive:true,body:null});
    }
  }
  const site=await open({path:'/',tool:'site'});
  assert.deepEqual(site.ai(),[{service:'chatgpt',signal:'ref',path:'/',tool:'site',eligible:false}]);
  const unknown=await open({path:'/namewaves/private/secret/',controls:false});
  assert.deepEqual(unknown.ai(),[{service:'chatgpt',signal:'ref',path:'',tool:'namewaves',eligible:false}]);
});

test('one first use per qualifying open for generic actions and feature tools',async t=>{
  const open=browser(t);
  for(const tool of ['namewaves','businessbench']){
    const {requests,ai,click}=await open({tool,path:'/'+tool+'/'});
    await click(false);
    assert.equal(ai().length,1);
    await click();
    await click();
    assert.deepEqual(ai()[1],{action:receipt});
    assert.equal(ai().length,2);
    assert.equal(requests.filter(r=>r.data.type===(tool==='namewaves'?'tool-action':'tool-activity')).length,1);
  }
});

test('early actions wait for the group receipt, no replay on failure or expired eligibility',async t=>{
  const open=browser(t);
  for(const state of ['ready','expired','opt-out','owner','error']){
    const arrival=Promise.withResolvers();
    const {parent,ai,click}=await open({arrived:arrival.promise});
    await click();
    assert.equal(ai().length,1);
    if(state==='expired')t.mock.timers.tick(1800000);
    if(state==='opt-out')parent.navigator.globalPrivacyControl=true;
    if(state==='owner')parent.owner=true;
    arrival.resolve({ok:state!=='error',headers:new Headers({'X-CoolCode-AI':receipt})});
    await settle();
    assert.equal(ai().length,state==='ready'?2:1);
  }
  const {ai,click}=await open({token:'hidden?bad'});
  await click();
  assert.equal(ai().length,1);
});

test('owners, privacy gates, automation, conflicting sources and unsuccessful views do not enter the report',async t=>{
  const open=browser(t);
  for(const flags of [{'coolcode:exclude-ai':'1'},{'coolcode:admin:remember':'yes'}]){
    const {ai,requests}=await open({flags});
    assert.equal(requests[0].data.ai,'chatgpt:ref');
    assert.deepEqual(ai(),[]);
  }
  for(const options of [{nav:'reload'},{nav:'back_forward'},{nav:'unknown'},{owner:true},{blocked:true},{ok:false},
    {navigator:{webdriver:true}},{navigator:{doNotTrack:'1'}},{navigator:{globalPrivacyControl:true}},
    {ref:'coolcode.ca',tag:'&utm_source=chatgpt'},{ref:'other.com'},{tag:'&utm_source=claude'},
    {initial:''},{initial:'https://example.org/namewaves/'},{path:'/admin/'},{path:'/noticeguide/private/'},
    {tool:'pwncheck-kanon'},{tool:'noticeguide'}]){
    const {ai,click}=await open(options);
    await click();
    assert.deepEqual(ai(),[],JSON.stringify(options));
  }
  const view=Promise.withResolvers();
  const {ai,parent}=await open({view:view.promise});
  parent.owner=true;
  view.resolve({ok:true});
  await settle();
  assert.deepEqual(ai(),[]);
});
