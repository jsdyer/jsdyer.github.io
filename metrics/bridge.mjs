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

// Count at most one sign of use on a tool. Never read the key, coordinates,
// target or input. Neither client state nor the report carries a visit ID.
function watchTool(parent,tool,nav,sent) {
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
      parent.document.visibilityState==='visible';
  }
  function deliver(response) {
    if(response?.ok && eligible())return post({type:'engaged',tool,nav});
  }
  function seen(e) {
    if(!e.isTrusted || parent.document.visibilityState!=='visible')return;
    stop();
    // An early press can precede the counter response on a slow connection.
    // Queue only this callback, never the event or any details of the press.
    if(eligible())sent.then(deliver).catch(()=>{});
  }
  parent.addEventListener('pointerdown',seen,options);
  parent.addEventListener('keydown',seen,options);
  window.addEventListener('pagehide',stop,options);
  sent.then(response=>{if(!response?.ok)stop();});
}
if (SERVICE && location.origin === 'https://coolcode.ca' && permitted(window.parent)) {
  const parent=window.parent;
  let counted=false;
  const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  window.countToolEvent = event => {
    if(!permitted(parent))return;
    if (!event || typeof event.tool !== 'string' || event.tool.length > 64 || !slug.test(event.tool)) return;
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
    } else return;
    if (data.type === 'pageview' && data.tool === 'site' && typeof event.page === 'string' &&
        /^[a-f0-9]{16}$/.test(event.page)) data.page = event.page;
    const sent=post(data);
    if(data.type==='pageview' && data.tool!=='site' && !data.automated &&
        (data.nav==='navigate'||data.nav==='history')) {
      watchTool(parent,data.tool,data.nav,sent);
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
