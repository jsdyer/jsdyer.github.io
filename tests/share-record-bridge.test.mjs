import test from 'node:test';
import assert from 'node:assert/strict';

const origin='https://coolcode.ca', archive='/postmarkplaces/archive/';
let page=0;
function fixture(t){
  globalThis.location={origin};
  t.after(()=>{delete globalThis.window;delete globalThis.location;});
  let posts, accepted;
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    posts.push({url,...options});
    return {ok:accepted,status:accepted?204:400};
  });
  return async ({ref='https://m.facebook.com/groups/a/posts/1?private',nav='navigate',
    initial=archive+'?fbclid=private#office=11370',navigator={},owner=false,
    tool='postmarkplaces',ok=true,blocked=false}={})=>{
    posts=[]; accepted=ok;
    const parent={navigator,location:new URL(archive+'#office=20331',origin),
      document:{referrer:ref,visibilityState:'visible',querySelectorAll:()=>[]},
      performance:{getEntriesByType:()=>[{type:nav,name:initial&&origin+initial}]},
      localStorage:{getItem:()=>{if(blocked)throw Error('disabled');return owner?'1':null;},setItem(){}},
      addEventListener(){}};
    globalThis.window={parent,top:parent,addEventListener(){}};
    await import('../metrics/bridge.mjs?office-test='+ ++page);
    for(let i=0;i<2;i++)window.countToolEvent?.({tool,type:'pageview'});
    await new Promise(resolve=>setImmediate(resolve));
    return posts;
  };
}

test('office landing uses the external navigation once even after the archive hash changes',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  const open=fixture(t);
  for(const [initial,id] of [[undefined,11370],[archive+'index.html#mode=offices&office=29404&q=private',29404]]){
    const requests=await open({initial});
    assert.equal(requests.length,2);
    const [view,record]=requests;
    assert.equal(view.url,'https://intake.coolcode.ca/event');
    assert.doesNotMatch(view.body,/office|11370|20331|29404|private|groups/);
    assert.deepEqual(record,{
      url:'https://api.coolcode.ca/share-office',method:'POST',credentials:'omit',
      referrerPolicy:'no-referrer',redirect:'error',keepalive:true,headers:{'Content-Type':'text/plain'},
      body:JSON.stringify({domain:'facebook.com',office:id})
    });
  }
});

test('no record report on missing or bad landing, other pages, automation, opt out, or failed count',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  const open=fixture(t);
  const bad=['','/postmarkplaces/#office=1',archive,archive+'?office=1',
    ...['office=29405','office=0','office=12x','office=1&office=2','q=123','line=42'].map(s=>archive+'#'+s)];
  for(const opts of [...bad.map(initial=>({initial})),{blocked:true},{owner:true},{ref:origin+'/another'},
    {ref:''},{ref:'http://localhost'},{nav:'reload'},{nav:'back_forward'},{ok:false},
    {tool:'namewaves'},{navigator:{webdriver:true}},{navigator:{globalPrivacyControl:true}},{navigator:{doNotTrack:'1'}}]){
    const posts=await open(opts);
    assert.ok(posts.every(p=>p.url==='https://intake.coolcode.ca/event'),JSON.stringify(opts));
  }
});
