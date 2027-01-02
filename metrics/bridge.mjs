import {referralDomain} from './referral-site.mjs';
const SERVICE = 'https://intake.coolcode.ca';

// A missing referrer is common even when the browser knows how the page
// opened. Never classify missing navigation timing as a fresh open.
function navigation(parent) {
  try {
    const mode=parent.performance.getEntriesByType('navigation')[0]?.type;
    if(mode==='back_forward')return 'history';
    if(mode==='reload'||mode==='navigate')return mode;
  } catch { /* Navigation timing is optional. */ }
  return 'unknown';
}
// Resolve only fixed categories locally. Never send a subdomain, path or query.
function searchHost(host,site) {
  if(site==='google.com'||site==='google.ca')
    return host===site||host==='www.'+site?'google':'googleOther';
  if(site==='duckduckgo.com' && /^(?:(?:www|html|lite)\.)?duckduckgo\.com$/.test(host))return 'duckduckgo';
  if(site==='bing.com' && /^(?:www\.)?bing\.com$/.test(host))return 'bing';
}
function referralGroup(response){
  const referral=response.headers?.get?.('X-CoolCode-Referral');
  return referral && /^\d{4}-\d\d-\d\d\|(google|googleOther|duckduckgo|bing)\|[0-9a-f]{24}$/.test(referral)?{referral}:{};
}
// Test the initial navigation before an app can replace its visible URL.
// Only the fixed signal below can leave this page, never a query or subdomain.
const assistants=new Map([
  ['chatgpt.com','chatgpt'],['chat.openai.com','chatgpt'],
  ['claude.ai','claude'],['perplexity.ai','perplexity'],
  ['gemini.google.com','gemini'],['copilot.microsoft.com','copilot'],
  ['grok.com','grok'],['chat.deepseek.com','deepseek'],['chat.mistral.ai','mistral']
]);
const assistantNames=new Set(assistants.values());
function aiSignal(parent,via){
  try{
    if(via==='internal')return;
    const ref=parent.document.referrer;
    const host=ref?new URL(ref).hostname.toLowerCase().replace(/\.$/,''):'';
    const source=assistants.get(host)||assistants.get(via);
    const initial=parent.performance.getEntriesByType('navigation')[0]?.name;
    const params=initial?new URL(initial).searchParams:new URLSearchParams(parent.location.search);
    const values=params.getAll('utm_source').map(v=>v.trim().toLowerCase());
    const tags=new Set(values.map(v=>assistants.get(v)||(assistantNames.has(v)?v:'')));
    const tag=[...tags].find(Boolean);
    if(tag&&(tags.size>1||(source&&source!==tag)||(!source&&ref)))return 'conflict';
    if(!source&&!tag)return 'none';
    return (source||tag)+':'+(source&&tag?'both':source?'ref':'tag');
  }catch{return;}
}

function sourceOfPage(parent,nav,data) {
  if(nav==='reload'||nav==='history')return nav;
  try {
    const previous=parent.document.referrer;
    if(!previous)return 'unknown';
    const url=new URL(previous);
    if(!['http:','https:'].includes(url.protocol) || url.username || url.password)return 'unknown';
    const host=url.hostname.replace(/\.$/,'');
    const site=referralDomain(host);
    const group=searchHost(host,site);
    if(group)data.searchSource=group;
    if(site==='coolcode.ca')return 'internal';
    return site||'unknown';
  } catch {
    return 'unknown';
  }
}

function permitted(parent) {
  try {
    return parent !== window && parent.location.origin === 'https://coolcode.ca' &&
      parent === window.top && parent.navigator.globalPrivacyControl !== true &&
      parent.navigator.doNotTrack !== '1' && parent.doNotTrack !== '1' &&
      navigator.globalPrivacyControl !== true && navigator.doNotTrack !== '1' && window.doNotTrack !== '1';
  } catch { return false; }
}

// Do not assume an unmarked browser if a privacy setting cannot be read.
function canShare(parent) {
  try {
    return permitted(parent) && !parent.document.prerendering &&
      parent.navigator.webdriver!==true && parent.localStorage.getItem('coolcode:exclude-browser')!=='1';
  } catch { return false; }
}

function sendAi(payload) {
  return fetch('https://api.coolcode.ca/share-ai',{
    method:'POST',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',
    keepalive:true,headers:{'Content-Type':'text/plain'},body:JSON.stringify(payload)
  });
}

function canShareAi(parent) {
  try {
    return canShare(parent) &&
      parent.localStorage.getItem('coolcode:exclude-ai')!=='1' &&
      parent.localStorage.getItem('coolcode:admin:remember')!=='yes';
  } catch { return false; }
}

// An optional report independent of the all-traffic counter. Never forward a
// conversation URL, query, fragment, event details or a changed in-app route.
function aiArrival(parent,data,sent) {
  const [service,signal]=(data.ai||'').split(':');
  if(!assistantNames.has(service)||!['tag','ref','both'].includes(signal)||
     data.automated||!canShareAi(parent))return;
  const {tool}=data, eligible=data.actions===true;
  if(tool==='admin'||tool==='noticeguide'||tool==='pwncheck-kanon')return;
  const expires=Date.now()+30*60*1000;
  const token=(async()=>{
    const landing=new URL(parent.performance.getEntriesByType('navigation')[0].name);
    if(landing.origin!=='https://coolcode.ca'||/^\/(admin|noticeguide|pwncheck-kanon)(?:\/|$)/i.test(landing.pathname))return;
    if(!(await sent)?.ok || !canShareAi(parent))return;
    const {safeAiLanding}=await import('./ai-landing.mjs');
    const path=safeAiLanding(landing.pathname);
    if(!canShareAi(parent))return;
    const response=await sendAi({service,signal,tool,path,eligible});
    if(eligible && response?.ok)return response.headers.get('X-CoolCode-AI');
  })().catch(()=>null);
  if(!eligible)return;

  // Both action observers already identify the first committed use. Keep
  // only the group receipt in memory if that use precedes its delivery.
  let used=false;
  const allowed=()=>Date.now()<expires && canShareAi(parent);
  return ()=>{
    if(used||!allowed())return;
    used=true;
    token.then(action=>{
      if(typeof action==='string' && /^[A-Za-z0-9_-]{32,128}$/.test(action) && allowed())
        return sendAi({action});
    }).catch(()=>{});
  };
}

// Read only the original landing. The archive replaces its hash as a reader
// searches and opens other offices. Skip browsers without the original URL.
// The December 18 LAC index contains every public office ID from 1 to 29404.
async function reportOffice(parent,domain,sent) {
  if(!domain || domain==='coolcode.ca' || referralDomain(domain)!==domain)return;
  const landing=new URL(parent.performance.getEntriesByType('navigation')[0].name);
  if(landing.origin!=='https://coolcode.ca' ||
     !['/postmarkplaces/archive/','/postmarkplaces/archive/index.html'].includes(landing.pathname))return;
  const ids=new URLSearchParams(landing.hash.slice(1)).getAll('office');
  if(ids.length!==1 || !/^[1-9]\d{0,4}$/.test(ids[0]) || Number(ids[0])>29404)return;
  if(!canShare(parent) || !(await sent)?.ok || !canShare(parent))return;
  // One separate count. No referrer URL, other hash values, query, or retry ID.
  await fetch('https://api.coolcode.ca/share-office',{
    method:'POST',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',
    keepalive:true,headers:{'Content-Type':'text/plain'},
    body:JSON.stringify({domain,office:Number(ids[0])})
  });
}

// Optional flags on the existing pageview. No browser key, prior date,
// previous tool, expiry or path leaves the tab.
const visitKey='coolcode:last-tool-day',journeyKey='coolcode:tool-visit';
const sources=new Set(['google','googleOther','duckduckgo','bing','other']);
const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
function visitSignals(parent,data) {
  const now=Date.now();
  try {
    const storage=parent.localStorage;
    const today=new Date(now).toISOString().slice(0,10),previous=storage.getItem(visitKey);
    if(previous!==today){
      const prior=/^\d{4}-\d\d-\d\d$/.test(previous) && previous<today &&
        Number.isFinite(Date.parse(previous)) && new Date(previous).toISOString().slice(0,10)===previous;
      storage.setItem(visitKey,today);
      data.visitDay=prior?'return':'first';
    }
  } catch { /* An unavailable date is not a new browser. */ }
  try {
    const tab=parent.sessionStorage,raw=tab.getItem(journeyKey),expires=now+30*60*1000;
    let prior;
    try { prior=JSON.parse(raw); } catch { /* Discard invalid local state. */ }
    const live=Number.isSafeInteger(prior?.expires) && prior.expires>now && prior.expires<=expires;
    const complete=live && Object.keys(prior).length===1;
    const active=live && typeof prior.tool==='string' && prior.tool.length<=64 && slug.test(prior.tool) &&
      !excludedTools.has(prior.tool) && sources.has(prior.source);
    if(data.searchSource || (!active && !complete)){
      tab.setItem(journeyKey,JSON.stringify({tool:data.tool,expires,source:data.searchSource||'other'}));
      data.journey='start';
    } else if(active && prior.tool!==data.tool){
      // Drop even the first tool and source as soon as a second one opens.
      // Keep the original deadline to avoid counting a third tool again.
      tab.setItem(journeyKey,JSON.stringify({expires:prior.expires}));
      data.journey='second';
      data.journeySource=prior.source;
    }
  } catch { /* Blocked tab storage must never prevent a normal pageview. */ }
}
// Only the direct receiver durably deduplicates retries. Each event gets an
// independent random nonce. Keep it out of payloads, URLs and browser storage.
function deliveryId() {
  if (typeof globalThis.crypto?.randomUUID === 'function') return crypto.randomUUID();
  // Browsers with Web Crypto predating randomUUID can still send v4 IDs.
  if (typeof globalThis.crypto?.getRandomValues !== 'function') return null;
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, b => b.toString(16).padStart(2,'0')).join('');
  return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
// The final destination only accepts the original UUID. Older Workers
// reject this path, so a rollback cannot mint a second receipt.
const outageEndpoint = 'https://api.coolcode.ca/event-backup';
async function directPost(body,allow=()=>true) {
  const id = deliveryId();
  if (!id) return null;
  const headers = {'Content-Type':'text/plain;cc=' + id};
  for (let attempt=0; attempt<3; attempt++) {
    if (attempt===1) await new Promise(resolve=>setTimeout(resolve, 750 + Math.random()*500));
    if (!permitted(window.parent)||!allow()) return null;
    const controller = new AbortController();
    const timer = setTimeout(()=>controller.abort(), attempt===2 ? 10000 : 4000);
    try {
      const response = await fetch(attempt===2 ? outageEndpoint : SERVICE + '/event', {method:'POST',body,headers,
        credentials:'omit',referrerPolicy:'no-referrer',keepalive:true,redirect:'error',signal:controller.signal});
      if (attempt===2 || response.ok || (response.status !== 408 && response.status < 500)) return response;
    } catch {
      // The receiver may have committed before the response was lost.
    } finally {
      clearTimeout(timer);
    }
  }
  return null;
}
function post(data) {
  // Recheck at send time for changes made in Admin on another tab.
  // The marker is only for reporting. No account or device ID is sent.
  try {
    if (window.parent.localStorage.getItem('coolcode:exclude-browser') === '1') {
      data = {...data, ownerTraffic:true};
    } else if(data.type==='pageview' && data.nav==='navigate' && !data.automated && !excludedTools.has(data.tool)){
      visitSignals(window.parent,data);
    }
  } catch {
    // Keep the normal measurement when local storage is unavailable.
  }
  if (SERVICE === 'https://intake.coolcode.ca') return directPost(JSON.stringify(data));
  return fetch(SERVICE + '/event', {method:'POST', body:JSON.stringify(data), headers:{'Content-Type':'text/plain'},
    credentials:'omit',referrerPolicy:'no-referrer',keepalive:true}).catch(() => null);
}

// Only committed control changes and specific task activations qualify.
// Match markup locally. Never inspect field values, key names, files or URLs.
// Custom result or map controls can opt in with data-coolcode-action.
const outsideTask='cc-finder,cc-notice,cc-discovery,cc-links,nav,footer,[role=navigation],[role=menu],'+
  'form[method=dialog],[formmethod=dialog],[inert],[readonly]';
const taskFields='select,textarea,input:not([type]),'+
  'input:is([type=text],[type=search],[type=number],[type=range],[type=date],[type=month],'+
  '[type=week],[type=time],[type=datetime-local],[type=file],[type=color])';
const taskButtons=[
  'a[download][href]', 'input[type=checkbox]', 'input[type=radio]',
  'button[data-city]', 'button[data-example]', 'button[data-filter]', 'button[data-result]',
  'button[aria-controls~="map"]', 'button[aria-controls~="results"]',
  'button:is(#export,#csv,#download,#calculate,#compare,#apply,#run,#demo,#try-example)',
  'button:is(#random,#random-name,#century-random,#fit-results,#swap-routes,#swap-days)',
  '.leaflet-marker-icon[role=button]', '[data-coolcode-action]'
].join(',');
// These IDs have a specific meaning on their own tool only.
const localButtons=new Map([
  // Match the state before the tool handles a press. The active tab is a no-op.
  ['terminalpulse','#pace button:is(#pace-total,#pace-daily)[aria-pressed=false]'],
  ['carecompass','button[data-shift][aria-controls=shift-bars][aria-pressed=false]'],
  ['mainstreetcensus','button#try-band'],
  ['respiratoryseasons','#peak-calendar button:is([data-season-choice],[data-peak])[aria-pressed=false]'],
  ['postmarkplaces','.counter button[data-step],.counter button[data-send][aria-pressed=false]'],
  ['namewaves','button:is(#widest,#nearest,#to-peak)'],
  ['statusledger','button:is(#export-csv,#export-json)'],
  ['datadrawer','button:is(#remix,#shuffle,#restartStream)']
]);
function activations(tool) {
  const extra=localButtons.get(tool);
  return extra?taskButtons+','+extra:taskButtons;
}
function toolAction(event,tool) {
  const el=event.target;
  if(!el?.closest?.('main,[role=main]') || event.isComposing ||
      el.closest(outsideTask+',[hidden],:disabled,[aria-disabled=true]'))return false;
  if(event.type==='change')return el.matches(taskFields);
  // A dialog's close button can submit a form. An empty form or
  // requestSubmit() without activation does not establish a task either.
  if(event.type==='submit')return el.matches('form') &&
    !event.submitter?.closest(outsideTask) && el.ownerDocument.defaultView.navigator.userActivation?.isActive &&
    Boolean(el.querySelector(taskFields+',input[type=checkbox],input[type=radio]'));
  // Ignore programmatic checkbox clicks: their change event can be trusted.
  return Boolean(el.closest(activations(tool)));
}

// Two independent one-shot observers. A first press can precede an action
// or be the only interaction. Neither report carries a visit ID.
function watchTool(parent,tool,nav,sent,type,aiAction) {
  const controller=new AbortController();
  const options={capture:true,passive:true,signal:controller.signal};
  const lifetime=30*60*1000, expires=Date.now()+lifetime;
  const timer=setTimeout(stop,lifetime);
  function stop() {
    clearTimeout(timer);
    controller.abort();
  }
  function eligible() {
    return Date.now()<expires && permitted(parent) && parent.navigator.webdriver!==true &&
      parent.document.visibilityState==='visible' && !parent.document.prerendering;
  }
  function deliver(response) {
    if(response?.ok && eligible()){
      if(type==='tool-action')aiAction?.();
      return post({type,tool,nav,...(type==='tool-action'?referralGroup(response):{})});
    }
  }
  function seen(e) {
    if(!e.isTrusted || parent.document.visibilityState!=='visible')return;
    if(type==='tool-action' && !toolAction(e,tool))return;
    stop();
    // An early press can precede the counter response on a slow connection.
    // Queue only this callback, never the event or any details of the press.
    if(eligible())sent.then(deliver).catch(()=>{});
  }
  const events=type==='tool-action'?['change','submit','click']:['pointerdown','keydown'];
  for(const name of events)parent.addEventListener(name,seen,options);
  window.addEventListener('pagehide',stop,options);
  sent.then(response=>{if(!response?.ok)stop();});
}
// Load the six tools' optional rules only within their own public routes.
// The original accepted open is the sole pageview, even on a failed import.
const excludedTools=new Set(['site','noticeguide','pwncheck-kanon']);
const groups=new Map([
  ['businessbench','commercial'],['importtrail','commercial'],['gamblingregulatorwatch','commercial'],
  ['robotwatch','explorers'],['domainalmanac','explorers'],['sharewareshelf','explorers']
]);
// Only mark pages with a recognised control as instrumented. In particular,
// a tool's static article or result page can have a main region but no task.
// Some tools enable or reveal their controls after their data arrives.
// The event check above still requires a usable control at action time.
const featureControls=new Map([
  ['businessbench','#industry-find,#industry-go,select#region,#compare input,#scenario input,button[data-example],'+
    '#history-slider,#book-random,#rent-rate,#duo-swap,select#both-region,select#rent-area,select#rent-industry,#try-example'],
  ['importtrail','#catalog-filter #run-search,button[data-aisle],#firms-filter input[name=name],'+
    '#entry-find,#comparison-find,#pickers select,#compare-from,#list-download,#share-mode,details.origin > summary'],
  ['gamblingregulatorwatch','#quick-search input,#query,#site-input,#fold-day,#regulator-filter,#compare-a,'+
    '#action-query,#action-regulator,.fee-card input,#example-site,#fold-groups'],
  ['robotwatch','#play,#search,#filter,#compare-clue,#experiment-day,#crawl-search,#request-csv,#choices button'],
  ['domainalmanac','#place,#pair,#trim,#reverse-position,#word-form input,#period,#tld,#also,#compare-input,#keyword-form input,#metrics button,#export'],
  ['sharewareshelf','#speed,#q,#minutes,#disks,#goBudget,#random,#shelf button[data-id]']
]);
const requiredRegions=new Map([
  ['robotwatch','#archive-ready'],['domainalmanac','#controls'],['sharewareshelf','#shelf']
]);
export function hasActionControl(doc,tool) {
  if(excludedTools.has(tool))return false;
  const region=requiredRegions.get(tool);
  if(region&&!doc.querySelector(region))return false;
  const selector=groups.has(tool)?featureControls.get(tool):taskFields+','+activations(tool);
  if(!selector)return false;
  for(const el of doc.querySelectorAll(':is(main,[role=main]) :is('+selector+')')){
    if(!el.closest(outsideTask))return true;
  }
  return false;
}
function watchActivity(parent,tool,nav,sent,aiAction) {
  const group=groups.get(tool);
  const expires=Date.now()+30*60*1000;
  const eligible=()=>Date.now()<expires&&permitted(parent)&&parent.navigator.webdriver!==true;
  const path='../assets/activity-'+group;
  Promise.all([import('../assets/activity-tracker.mjs'),import(path+'.mjs'),
    fetch(path+'.json',{credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'}).then(r=>r.ok?r.json():null)
  ]).then(([tracker,rules,registry])=>{
    if(!eligible()||!registry?.[tool]?.features)return;
    const send=payload=>sent.then(response=>{
      if(response?.ok&&eligible()&&parent.document.visibilityState==='visible'&&!parent.document.prerendering){
        if(payload.used)aiAction?.();
        return post({type:'tool-activity',tool,nav,...payload,...(payload.used?referralGroup(response):{})});
      }
    }).catch(()=>{});
    const stop=tracker.observe(parent,tool,registry[tool].features,rules[group],send,eligible);
    sent.then(response=>{if(!response?.ok)stop();}).catch(stop);
  }).catch(()=>{ /* Metrics must never block a tool. */ });
}
if (SERVICE && location.origin === 'https://coolcode.ca' && permitted(window.parent)) {
  const parent=window.parent;
  let counted=false;
  let pageTool;
  const reported=new Set();
  function consent(){
    try{return parent.sessionStorage.getItem('coolcode:vps-diagnostics-consent')==='enabled';}
    catch{return false;}
  }
  function diagnostic({tool,source,kind,line,column,via}){
    if(SERVICE!=='https://intake.coolcode.ca'||tool!==pageTool||!consent()||reported.size>=3||
        ['noticeguide','pwncheck-kanon'].includes(tool)||
        !['app.js','app.mjs','main.js','main.mjs','model.js','model.mjs','index.js','index.mjs',
          'script.js','script.mjs','ui.js','ui.mjs','common.js','common.mjs','tool-metrics.js','tool-index.js',
          'featured.js','inline','other-module'].includes(source)||
        !['TypeError','ReferenceError','RangeError','SyntaxError','URIError','EvalError','AggregateError','Error'].includes(kind)||
        !['error','rejection'].includes(via)||!Number.isSafeInteger(line)||line<1||line>1000000||
        !Number.isSafeInteger(column)||column<0||column>1000000)return;
    const signature=[source,line,column,kind].join('|');
    if(reported.has(signature))return;
    reported.add(signature);
    const safe={type:'browser-error',tool,kind,source,line,column,via,consent:true,automated:parent.navigator.webdriver===true};
    directPost(JSON.stringify(safe),consent).catch(()=>{});
  }
  let questionPage;
  function question({tool,target,kind}) {
    const page=questionPage;
    if(!page||page.tool!==tool||tool===target||typeof target!=='string'||target.length>64||!slug.test(target)||
       excludedTools.has(target)||parent.document.visibilityState!=='visible'||parent.document.prerendering||
       parent.navigator.webdriver===true)return;
    if(kind==='show'&&!page.target)page.target=target;
    else if(kind==='follow'&&target===page.target&&!page.followed)page.followed=true;
    else return;
    page.sent.then(response=>{
      if(response?.ok&&permitted(parent)&&parent.navigator.webdriver!==true)
        return post({type:'suggestion',tool,target,kind,nav:page.nav});
    }).catch(()=>{});
  }
  let oldWebPage;
  const choices=new Set();
  function oldWeb(event) {
    if(!oldWebPage||event.tool!=='site'||parent.navigator.webdriver===true||
        parent.document.visibilityState!=='visible')return;
    const {experience,open,year,city}=event;
    if(!['explorer','canada','evening'].includes(experience))return;
    const data={type:'old-web',tool:'site',experience};
    const fresh=key=>{
      const id=experience+'|'+key;
      if(choices.has(id))return false;
      choices.add(id);
      return true;
    };
    if(open===true&&fresh('open'))data.open=true;
    if(Number.isInteger(year)&&year>=(experience==='evening'?1984:1948)&&year<=2026&&fresh(year))data.year=year;
    if(experience!=='explorer'&&typeof city==='string'&&/^city[a-z0-9]{3,70}$/.test(city)&&fresh(city))data.city=city;
    if(data.open||data.year||data.city)oldWebPage.then(response=>{
      if(response?.ok&&permitted(parent))return post(data);
    }).catch(()=>{});
  }
  window.countToolEvent = event => {
    if(!permitted(parent))return;
    if (!event || typeof event.tool !== 'string' || event.tool.length > 64 || !slug.test(event.tool)) return;
    if(event.type==='browser-error')return diagnostic(event);
    if(event.type==='suggestion')return question(event);
    if(event.type==='old-web')return oldWeb(event);
    const data = {type:event.type, tool:event.tool};
    if (event.type === 'impression' || event.type === 'click') {
      if (!['a','b'].includes(event.variant) || typeof event.experiment !== 'string' ||
          event.experiment.length > 48 || !slug.test(event.experiment)) return;
      data.variant = event.variant; data.experiment = event.experiment;
    } else if (event.type === 'pageview' && !counted) {
      counted=true;
      pageTool=event.tool;
      data.nav=navigation(parent);
      data.via=sourceOfPage(parent,data.nav,data);
      if(data.nav==='navigate')data.ai=aiSignal(parent,data.via);
      if(parent.navigator.webdriver===true)data.automated=true;
      if(!data.automated && !excludedTools.has(data.tool) &&
          (data.nav==='navigate'||data.nav==='history')) {
        if(groups.has(data.tool)){
          if(parent.location.pathname.startsWith('/'+data.tool+'/') && hasActionControl(parent.document,data.tool))
            data.activity=data.actions=true;
        }else if(hasActionControl(parent.document,data.tool))data.actions=true;
      }
    } else return;
    if (data.type === 'pageview' && data.tool === 'site' && typeof event.page === 'string' &&
        /^[a-f0-9]{16}$/.test(event.page)) data.page = event.page;
    const sent=post(data);
    const aiAction=data.type==='pageview' && data.nav==='navigate' && data.ai
      ? aiArrival(parent,data,sent) : undefined;
    if(data.type==='pageview' && data.tool==='postmarkplaces' && data.nav==='navigate' && !data.automated)
      reportOffice(parent,data.via,sent).catch(()=>{});
    if(data.type==='pageview'&&data.page==='9be80506c7b5b08a'&&!data.automated)oldWebPage=sent;
    if(data.type==='pageview' && !excludedTools.has(data.tool) && !data.automated &&
        (data.nav==='navigate'||data.nav==='history')) {
      questionPage={sent,tool:data.tool,nav:data.nav};
      watchTool(parent,data.tool,data.nav,sent,'engaged');
      if(data.activity)watchActivity(parent,data.tool,data.nav,sent,aiAction);
      else if(data.actions)watchTool(parent,data.tool,data.nav,sent,'tool-action',aiAction);
    }
    // Only the visitor who opened the experiment can see this local readout.
    if(data.type==='pageview' && data.tool==='site')try {
      if(parent.location.pathname!=='/about/'||parent.location.hash!=='#referrer-test')return;
      const box=parent.document.getElementById('referrer-test');
      if(!box)return;
      box.dataset.observed='true';
      const labels={unknown:'No usable referrer',internal:'Within CoolCode',reload:'Reload',history:'Back or forward'};
      box.querySelector('output').textContent=labels[data.via]||data.via;
      const note=box.querySelector('[role=status]');
      note.textContent='Sending the normal pageview…';
      sent.then(response=>{
        note.textContent=response?.ok ? 'The counter responded to this pageview (HTTP '+response.status+').' :
          'The browser could not confirm delivery of this pageview.';
      });
    }catch { /* The report does not depend on the local display. */ }
  };
}
