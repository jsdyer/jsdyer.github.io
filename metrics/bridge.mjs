import {referralDomain} from './referral-site.mjs';
function sourceOfPage() {
  try {
    const parent=window.parent;
    const mode=parent.performance.getEntriesByType('navigation')[0]?.type;
    if(mode==='reload')return 'reload';
    if(mode==='back_forward')return 'history';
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
import {SERVICE} from '../assets/service.mjs';
if (SERVICE && window.parent !== window && location.origin === 'https://coolcode.ca' &&
    navigator.globalPrivacyControl !== true && navigator.doNotTrack !== '1') {
  const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  window.countToolEvent = event => {
    if (!event || typeof event.tool !== 'string' || event.tool.length > 64 || !slug.test(event.tool)) return;
    const data = {type:event.type, tool:event.tool};
    if (event.type === 'impression' || event.type === 'click') {
      if (!['a','b'].includes(event.variant) || typeof event.experiment !== 'string' ||
          event.experiment.length > 48 || !slug.test(event.experiment)) return;
      data.variant = event.variant; data.experiment = event.experiment;
    } else if (event.type !== 'pageview') return;
    if (data.type === 'pageview' && data.tool === 'site' && typeof event.page === 'string' &&
        /^[a-f0-9]{16}$/.test(event.page)) data.page = event.page;
    if (data.type === 'pageview') data.via=sourceOfPage();
    const sent=fetch(SERVICE + '/event', {method:'POST', body:JSON.stringify(data), headers:{'Content-Type':'text/plain'},
      credentials:'omit',referrerPolicy:'no-referrer',keepalive:true}).catch(() => null);
    // Only the visitor who opened the experiment can see this local readout.
    if(data.type==='pageview' && data.tool==='site')try {
      const parent=window.parent;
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
