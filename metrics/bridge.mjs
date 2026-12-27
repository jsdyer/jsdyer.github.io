import {referralDomain} from './referral-site.mjs';
import {SERVICE} from '../assets/service.mjs';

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
function sourceOfPage(parent,nav) {
  if(nav==='reload'||nav==='history')return nav;
  try {
    const previous=parent.document.referrer;
    if(!previous)return 'unknown';
    const url=new URL(previous);
    if(!['http:','https:'].includes(url.protocol) || url.username || url.password)return 'unknown';
    const site=referralDomain(url.hostname.replace(/\.$/,''));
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
      navigator.globalPrivacyControl !== true && navigator.doNotTrack !== '1';
  } catch { return false; }
}
function post(data) {
  return fetch(SERVICE + '/event', {method:'POST', body:JSON.stringify(data), headers:{'Content-Type':'text/plain'},
    credentials:'omit',referrerPolicy:'no-referrer',keepalive:true}).catch(() => null);
}

// Only committed control changes and specific task activations qualify.
// Match markup locally. Never inspect field values, key names, files or URLs.
// Custom result or map controls can opt in with data-coolcode-action.
const taskButtons=[
  'button[data-city]', 'button[data-example]', 'button[data-filter]', 'button[data-result]',
  'button[aria-controls~="map"]', 'button[aria-controls~="results"]',
  'button:is(#export,#csv,#download,#calculate,#compare,#apply,#run,#demo,#try-example)',
  'button:is(#random,#random-name,#century-random,#fit-results,#swap-routes,#swap-days)',
  '.leaflet-marker-icon[role=button]', '[data-coolcode-action]'
].join(',');
function toolAction(event) {
  const el=event.target;
  if(!el?.closest?.('main,[role=main]') || event.isComposing ||
      el.closest('cc-finder,cc-notice,cc-discovery,cc-links,nav,footer,[role=navigation],[role=menu],'+
        '[hidden],[inert],:disabled,[aria-disabled=true],[readonly]'))return false;
  if(event.type==='change')return el.matches('select,textarea,input:not([type]),'+
    'input:is([type=text],[type=search],[type=number],[type=range],[type=date],[type=month],'+
    '[type=week],[type=time],[type=datetime-local],[type=file],[type=color])');
  // requestSubmit() can generate a trusted submit without user activation.
  if(event.type==='submit')return el.matches('form') && el.ownerDocument.defaultView.navigator.userActivation?.isActive;
  // Ignore programmatic checkbox clicks: their change event can be trusted.
  return Boolean(el.closest('a[download][href],input[type=checkbox],input[type=radio],'+taskButtons));
}

// Two independent one-shot observers. A first press can precede an action
// or be the only interaction. Neither report carries a visit ID.
function watchTool(parent,tool,nav,sent,type) {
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
    if(response?.ok && eligible())return post({type,tool,nav});
  }
  function seen(e) {
    if(!e.isTrusted || parent.document.visibilityState!=='visible')return;
    if(type==='tool-action' && !toolAction(e))return;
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
function watchActivity(parent,tool,nav,sent) {
  const group=groups.get(tool);
  const expires=Date.now()+30*60*1000;
  const eligible=()=>Date.now()<expires&&permitted(parent)&&parent.navigator.webdriver!==true;
  const path='../assets/activity-'+group;
  Promise.all([import('../assets/activity-tracker.mjs'),import(path+'.mjs'),
    fetch(path+'.json',{credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'}).then(r=>r.ok?r.json():null)
  ]).then(([tracker,rules,registry])=>{
    if(!eligible()||!registry?.[tool]?.features)return;
    const send=payload=>sent.then(response=>{
      if(response?.ok&&eligible()&&parent.document.visibilityState==='visible'&&!parent.document.prerendering)
        return post({type:'tool-activity',tool,nav,...payload});
    }).catch(()=>{});
    const stop=tracker.observe(parent,tool,registry[tool].features,rules[group],send,eligible);
    sent.then(response=>{if(!response?.ok)stop();}).catch(stop);
  }).catch(()=>{ /* Metrics must never block a tool. */ });
}
if (SERVICE && location.origin === 'https://coolcode.ca' && permitted(window.parent)) {
  const parent=window.parent;
  let counted=false;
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
  const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  window.countToolEvent = event => {
    if(!permitted(parent))return;
    if (!event || typeof event.tool !== 'string' || event.tool.length > 64 || !slug.test(event.tool)) return;
    if(event.type==='suggestion')return question(event);
    if(event.type==='old-web')return oldWeb(event);
    const data = {type:event.type, tool:event.tool};
    if (event.type === 'impression' || event.type === 'click') {
      if (!['a','b'].includes(event.variant) || typeof event.experiment !== 'string' ||
          event.experiment.length > 48 || !slug.test(event.experiment)) return;
      data.variant = event.variant; data.experiment = event.experiment;
    } else if (event.type === 'pageview' && !counted) {
      counted=true;
      data.nav=navigation(parent);
      data.via=sourceOfPage(parent,data.nav);
      if(parent.navigator.webdriver===true)data.automated=true;
      if(!data.automated && !excludedTools.has(data.tool) &&
          (data.nav==='navigate'||data.nav==='history')) {
        if(groups.has(data.tool)){
          if(parent.location.pathname.startsWith('/'+data.tool+'/'))data.activity=data.actions=true;
        }else if(parent.document.querySelector('main,[role=main]'))data.actions=true;
      }
    } else return;
    if (data.type === 'pageview' && data.tool === 'site' && typeof event.page === 'string' &&
        /^[a-f0-9]{16}$/.test(event.page)) data.page = event.page;
    const sent=post(data);
    if(data.type==='pageview'&&data.page==='9be80506c7b5b08a'&&!data.automated)oldWebPage=sent;
    if(data.type==='pageview' && !excludedTools.has(data.tool) && !data.automated &&
        (data.nav==='navigate'||data.nav==='history')) {
      questionPage={sent,tool:data.tool,nav:data.nav};
      watchTool(parent,data.tool,data.nav,sent,'engaged');
      if(data.activity)watchActivity(parent,data.tool,data.nav,sent);
      else if(data.actions)watchTool(parent,data.tool,data.nav,sent,'tool-action');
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
