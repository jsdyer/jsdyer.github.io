import {measuredFeatures} from './tool-link.mjs';
import {ownerFetch} from './session.mjs';
import {initializeOverview,openSection} from './overview.mjs';
import {sameSettings, makeSettings} from './lineup.mjs';
import {trafficSelection} from './traffic-filter.mjs';
import {initializeStats,privateRequest} from './stats.mjs';
import {initializeAddressExclusions} from './traffic-settings.mjs';
import {initializeSearchConsole} from './search-console.mjs';
import {initializePerformance,initializeRadar} from './tool-performance.mjs';
import {initializePatterns} from './crawler-patterns.mjs';
import {initializeBehaviour} from './crawler-behaviour.mjs';
import {initializeSearchCrawl} from './search-crawl.mjs';
import {initializeEdge} from './edge-requests.mjs';
import {initializeDrawer} from './data-drawer.mjs';
import {initializeScheduledChecks} from './scheduled-checks.mjs';
import {initializeServiceStatus} from './service-status.mjs';
import {initializeActivity} from './activity.mjs';
import {initializeCanadaChecks} from './canada-panel.mjs';
import {initializeVps} from './vps.mjs';
import {initializeCloudflareUsage} from './cloudflare-usage.mjs';
import {initializeBudget} from './d1-budget.mjs';
import {initializeHomepage,initializeV2} from './homepage.mjs';
import {initializeErrors} from './errors.mjs';
import {initializeProviders} from './provider-health.mjs';
import {initializeVerification} from './verification.mjs';
import {initializeIntegrity} from './integrity.mjs';
import {initializeOutcomes} from './tool-outcomes.mjs';
const $ = id => document.getElementById(id);
const api = 'https://api.github.com/repos/jsdyer/jsdyer.github.io/contents/data/featured.json';
export async function openDashboard(session, initialMetrics) {
  const fields = {a:[], b:[]};
  let baseline, valid, catalog;
  let experimentId = freshId();
  function freshId() { return 'home-' + new Date().toISOString().slice(0,10) + '-' + crypto.randomUUID().slice(0,8); }
  function renderEdition() {
    $('b-panel').hidden = $('mode').value !== 'ab';
    $('edition').textContent = 'Published configuration: ' + baseline.experiment + '. Changing an active lineup starts a new measurement period.';
  }
  function selections(key) {return fields[key].map(input => input.value);}
  function settings() { return makeSettings(baseline,$('mode').value,selections('a'),selections('b'),valid,experimentId); }
  function formatted(d) {return JSON.stringify(d,null,2)+'\n';}
  function bind() {
    const sorted = catalog.filter(x => x.access === 'browser').sort((a,b)=>a.title.localeCompare(b.title,'en-CA'));
    valid = new Set(sorted.map(x=>x.id));
    for (const key of ['a','b']) {
      baseline[key].forEach((selected, i)=>{
        const id = key+'-'+i, lab = document.createElement('label'), input = document.createElement('select');
        lab.htmlFor = input.id = id; lab.textContent = 'Position '+(i+1);
        for (const item of sorted) input.add(new Option(item.title,item.id));
        input.value = selected; $(key).append(lab,input); fields[key].push(input);
      });
    }
    $('mode').value = baseline.mode; $('mode').addEventListener('change',renderEdition); renderEdition();
    $('controls').disabled = false;
  }
  $('copy').addEventListener('click',async()=>{
    try {
      const value = formatted(settings());
      try { await navigator.clipboard.writeText(value); if (session.signal.aborted) return; $('save-status').textContent='Copied. Replace the configuration in the GitHub editor and commit the change.'; }
      catch { if (session.signal.aborted) return; $('copy-fallback').hidden=false; $('copy-fallback').textContent=value; $('copy-fallback').focus(); $('save-status').textContent='Select and copy the configuration below.'; }
    } catch (err) {$('save-status').textContent=err.message;}
  });
  $('lineup').addEventListener('submit',async e=>{
    e.preventDefault(); const token = session.token;
    try {
      const next = settings();
      if (sameSettings(next,baseline)) throw Error('The selected lineups already match the published configuration.');
      if (!token && !session.saved) return;
      $('controls').disabled=true;
      const headers={Accept:'application/vnd.github+json',Authorization:'Bearer '+token,'X-GitHub-Api-Version':'2022-11-28'};
      const request={headers,cache:'no-store',referrerPolicy:'no-referrer',credentials:'omit',redirect:'error',signal:session.signal};
      const response=await ownerFetch(session,'/admin/saved/featured',api+'?ref=main',request);
      if(response.status===401) return session.lock();
      if(!response.ok) throw Error('GitHub could not read the current configuration (HTTP '+response.status+').');
      const current=await response.json();
      const remote=JSON.parse(atob(current.content.replace(/\s/g,'')));
      if(!sameSettings(remote,baseline)) throw Error('The repository configuration changed after this page was published. Refresh after the latest deployment before saving.');
      const res=await ownerFetch(session,'/admin/saved/featured',api,{...request,method:'PUT',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({branch:'main',sha:current.sha,message:'Update homepage featured tools',content:btoa(formatted(next))})});
      if(res.status===401) return session.lock();
      if(res.status===403) throw Error('GitHub declined publishing. Use the GitHub editor or sign in with Contents write access to the catalogue repository.');
      if(!res.ok) throw Error(res.status===409?'Another edit was saved first. Reload after deployment.':'GitHub declined the save (HTTP '+res.status+'). Check the repository permission or use its editor.');
      baseline=next; experimentId=freshId(); renderEdition(); $('save-status').textContent='Saved to GitHub. The homepage will update after the Pages build finishes.';
    } catch(err) { if (!session.signal.aborted) $('save-status').textContent=err.message; }
    finally { if (!session.signal.aborted) $('controls').disabled=!baseline; }
  });
  const responses=await Promise.all(['/assets/tool-catalog.json','./featured.json','./measurement-tools.json'].map(path=>fetch(path,{cache:'no-store',credentials:'omit',signal:session.signal})));
  if(responses.some(r=>!r.ok)) throw Error('Catalogue data is unavailable. Reload to try again.');
  const loaded=await Promise.all(responses.map(r=>r.json()));
  [catalog,baseline]=loaded;
  // Keep one row per counter ID. Listings and integrity checks cover current hosts alone.
  const measured=[];
  function updateMeasured() {
    const features=measuredFeatures(catalog,loaded[2]);
    measured.splice(0, measured.length, ...catalog, ...features);
  }
  updateMeasured();
  if (session.signal.aborted) return;
  function describe() {
    const browser=catalog.filter(t=>t.access==='browser').length;
    $('health').textContent=catalog.length+' catalogue tools · '+browser+' available in the browser · '+(catalog.length-browser)+' install-only projects · '+(measured.length-catalog.length)+' additional sections included in tool totals';
  }
  describe();
  bind();
  // Reports and collector outcomes can refresh together in a long-lived tab.
  // Share the request and keep the last usable names during a failed deployment.
  let pending;
  function refreshNames() {
    return pending ??= (async () => {
      try {
        const signal=AbortSignal.any([session.signal,AbortSignal.timeout(5000)]);
        const response=await fetch('/assets/tool-catalog.json',{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal});
        if(!response.ok) return;
        const next=await response.json();
        if(signal.aborted || !Array.isArray(next) || !next.length ||
          !next.every(t=>t && typeof t.id==='string' && typeof t.title==='string' && typeof t.url==='string') ||
          JSON.stringify(next)===JSON.stringify(catalog)) return;
        catalog.splice(0,catalog.length,...next);
        updateMeasured();
        describe();
        const sorted=catalog.filter(x=>x.access==='browser').sort((a,b)=>a.title.localeCompare(b.title,'en-CA'));
        valid=new Set(sorted.map(t=>t.id));
        for(const input of [...fields.a,...fields.b]) {
          const selected=input.value;
          input.replaceChildren(...sorted.map(t=>new Option(t.title,t.id)));
          input.value=selected;
        }
      } catch { /* Private reporting still works with the previous catalogue. */ }
    })().finally(()=>{pending=undefined;});
  }
  initializeAddressExclusions($('ip-exclusions'),session,privateRequest);
  const overview=initializeOverview(session);
  const bindTraffic=trafficSelection(initialMetrics);
  const reports=initializeStats(measured, session, initialMetrics, loaded[2],overview.observe('inbox'),refreshNames,bindTraffic);
  const showBudget=initializeBudget(session,privateRequest);
  initializeDrawer(measured, session, initialMetrics, bindTraffic,showBudget);
  initializeSearchConsole(measured, session);
  initializeEdge(measured,session);
  initializeSearchCrawl(catalog,session);
  initializeBehaviour(session);
  initializePatterns(session);
  initializePerformance(measured,session);
  initializeRadar(session);
  initializeActivity(session.signal);
  const samples = initializeScheduledChecks(session.signal, $('scheduled-checks'), $('errors-samples'),overview.observe('samples'),catalog);
  const errors=initializeErrors(session, measured, samples,overview.observe('worker'),refreshNames);
  const integrity=initializeIntegrity(session,catalog,overview.observe('integrity'),measured);
  const verification=initializeVerification(session,catalog,overview.observe('verification'));
  const providers=initializeProviders(session,catalog,overview.observe('credentials'));
  const observeOutcomes=overview.observe('outcomes');
  const outcomes=initializeOutcomes(session,report=>{
    observeOutcomes(report);
    integrity.update(report);
    verification.update(report);
    providers.update(report);
  },()=>Promise.allSettled([samples(true),errors()]),catalog,refreshNames);
  integrity.bind(outcomes);
  errors();
  samples();
  overview.bind([reports,outcomes,errors,providers.refreshInventory,()=>samples(true)]);
  $('dashboard').addEventListener('click',event=>{
    const link=event.target.closest('a[href^="#"],a[data-verify-tool]');
    if(!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)return;
    if(link.dataset.source==='worker'){
      $('errors-find').value='';
      $('errors-show').value='all';
      $('errors-show').dispatchEvent(new Event('change'));
    }
    if(!openSection(link.hash))return;
    event.preventDefault();
    if(link.dataset.verifyTool){
      history.pushState(null,'',link.href);
      verification.choose(link.dataset.verifyTool);
    }else if(location.hash!==link.hash)history.pushState(null,'',link.hash);
  },{signal:session.signal});
  window.addEventListener('popstate',()=>{
    if(location.hash==='#verification')verification.choose(new URL(location.href).searchParams.get('tool'));
  },{signal:session.signal});
  window.addEventListener('hashchange',()=>openSection(location.hash || '#overview'),{signal:session.signal});
  initializeServiceStatus(session.signal, samples);
  initializeCanadaChecks(session.signal);
  initializeCloudflareUsage(session,privateRequest);
  initializeVps(session,privateRequest);
  initializeHomepage(session);
  initializeV2(session,catalog);
}
