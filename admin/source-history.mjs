// One public metadata request per receiver. Never forward an owner session,
// dispatch evidence, workflow inputs, or run logs to the history panel.
const projects = {
  abusepulse: 'AbusePulse',
  beachsheet: 'Beach Sheet',
  bidwindow: 'Bid Window',
  bikecounts: 'Bike Counts',
  carecompass: 'Care Compass',
  documenttrail: 'Document Trail',
  gamblingregulatorwatch: 'Gambling Regulator Watch',
  langleychanges: 'Langley Changes',
  recallradar: 'Recall Radar',
  schoolcompass: 'School Compass',
  waitatlas: 'Wait Atlas'
};
export const receivers = Object.freeze(Object.keys(projects));
export const watchdogActor = 'jsdyer-coolcode-watchdog[bot]';
const workflow = 'vps-recovery.yml';
const pending = ['requested','queued','waiting','pending','in_progress'];
const failed = ['failure','timed_out','action_required','startup_failure'];
const other = ['skipped','cancelled','neutral','stale'];
const web = repo => 'https://github.com/jsdyer/'+repo+'/actions/';

export function latestReceiver(repo, data) {
  const rows = data?.workflow_runs;
  if (!receivers.includes(repo) || !Array.isArray(rows) || !Number.isSafeInteger(data.total_count) ||
      data.total_count<0 || rows.length!==Math.min(1,data.total_count)) throw Error('Unexpected history');
  if (!rows.length) return {repo, state:'quiet', label:'No matching run in GitHub history'};
  const run = rows[0];
  if (run?.actor?.login!==watchdogActor || run.event!=='workflow_dispatch' ||
      run.repository?.full_name!=='jsdyer/'+repo || run.head_branch!=='main' ||
      run.path!=='.github/workflows/'+workflow || !Number.isSafeInteger(run.id) || run.id<=0 ||
      typeof run.created_at!=='string' || !Number.isFinite(Date.parse(run.created_at))) {
    throw Error('Unverified history');
  }
  const when = new Date(run.created_at).toISOString().slice(0,16).replace('T',' ')+' UTC';
  const info = {repo, when, url:web(repo)+'runs/'+run.id};
  if (pending.includes(run.status) && run.conclusion===null) {
    return {...info, state:'active', label:run.status.replaceAll('_',' ')};
  }
  if (run.status!=='completed') throw Error('Unknown run status');
  if (run.conclusion==='success') return {...info, state:'passed', label:'Succeeded'};
  if (failed.includes(run.conclusion) || other.includes(run.conclusion)) {
    return {...info, state:failed.includes(run.conclusion)?'failed':'other', label:run.conclusion.replaceAll('_',' ')};
  }
  throw Error('Unknown conclusion');
}

export async function sourceHistory(signal, fetcher=fetch) {
  const query = new URLSearchParams({event:'workflow_dispatch', actor:watchdogActor, branch:'main', per_page:'1'});
  const queue = [...receivers], results = [];
  async function read() {
    while (queue.length) {
      signal.throwIfAborted();
      const repo = queue.shift();
      const url = 'https://api.github.com/repos/jsdyer/'+repo+'/actions/workflows/'+workflow+'/runs?'+query;
      try {
        const response = await fetcher(url, {
          signal:AbortSignal.any([signal,AbortSignal.timeout(10000)]),
          cache:'no-cache', credentials:'omit', referrerPolicy:'no-referrer', redirect:'error'
        });
        if (response.ok) results.push(latestReceiver(repo,await response.json()));
        else results.push({repo,state:'unavailable',label:[403,429].includes(response.status)?
          'GitHub access limited':'History unavailable · HTTP '+response.status});
      } catch {
        signal.throwIfAborted();
        results.push({repo,state:'unavailable',label:'Could not verify history'});
      }
    }
  }
  await Promise.all([read(),read(),read()]);
  signal.throwIfAborted();
  return results.sort((a,b)=>a.repo.localeCompare(b.repo));
}

// A frozen order keeps old pass summaries interpretable when tools are added.
export const passOrder = Object.freeze(['abusepulse','beachsheet','bidwindow','bikecounts','carecompass',
  'documenttrail','gamblingregulatorwatch','langleychanges','recallradar','schoolcompass','waitatlas']);
const labels = Object.freeze({
  skip:'Not selected',wait:'In cooldown',sent:'Submitted to GitHub',busy:'Workflow busy',
  disabled:'Workflow disabled',unsent:'Evidence not submitted',denied:'Source denied access',
  limited:'Source rate limit',timeout:'Source timed out',review:'Check changed or incomplete source',
  unavailable:'No usable evidence',unknown:'Unknown result'
});
const passRepo='jsdyer.github.io';
export function verifyPass(run) {
  const prefix='Source pass v1 ';
  if (run?.actor?.login!==watchdogActor || run.event!=='workflow_dispatch' || run.run_attempt!==1 ||
      run.repository?.full_name!=='jsdyer/'+passRepo || run.head_branch!=='main' ||
      run.path!=='.github/workflows/source-pass.yml' || !Number.isSafeInteger(run.id) || run.id<=0 ||
      typeof run.created_at!=='string' || !Number.isFinite(Date.parse(run.created_at)) ||
      run.status!=='completed' || run.conclusion!=='success' ||
      typeof run.display_title!=='string' || !run.display_title.startsWith(prefix)) throw Error('Unexpected pass');
  const codes=run.display_title.slice(prefix.length).split(' ');
  if (codes.length!==passOrder.length || codes.some(code=>!Object.hasOwn(labels,code))) throw Error('Unexpected codes');
  return {url:web(passRepo)+'runs/'+run.id,when:run.created_at,
    states:Object.fromEntries(passOrder.map((id,i)=>[id,labels[codes[i]]])),
    attempted:passOrder.filter((_,i)=>!['skip','wait','unknown'].includes(codes[i])),
    selected:codes.filter(code=>code!=='skip').length,
    sent:codes.filter(code=>code==='sent').length,
    waiting:codes.filter(code=>code==='wait').length};
}

export async function sourcePasses(signal, fetcher=fetch) {
  const query = new URLSearchParams({event:'workflow_dispatch',actor:watchdogActor,branch:'main',status:'success',per_page:'14'});
  try {
    const res=await fetcher('https://api.github.com/repos/jsdyer/'+passRepo+'/actions/workflows/source-pass.yml/runs?'+query,{
      signal:AbortSignal.any([signal,AbortSignal.timeout(10000)]),cache:'no-cache',credentials:'omit',
      referrerPolicy:'no-referrer',redirect:'error'
    });
    if(!res.ok)throw Error('Unavailable');
    const data=await res.json();
    if (!Number.isSafeInteger(data.total_count) || data.total_count<0 || !Array.isArray(data.workflow_runs) ||
        data.workflow_runs.length!==Math.min(data.total_count,14)) throw Error('Incomplete');
    return data.workflow_runs.map(verifyPass).sort((a,b)=>Date.parse(b.when)-Date.parse(a.when));
  } catch {
    signal.throwIfAborted();
    return null;
  }
}

export function showPasses(passes, box, link) {
  const latest=passes?.[0];
  const p=document.createElement('p');
  if(!latest) {
    p.textContent=passes?'No VPS summary received yet. Check the installed collector and its timer.':
      'Could not read the VPS summaries. Receiver history is shown separately.';
  }else{
    const ago=Date.now()-Date.parse(latest.when);
    const when=latest.when.slice(0,16).replace('T',' ')+' UTC';
    p.append(link('Last VPS report · '+when,latest.url),
      ' · '+latest.selected+' selected · '+latest.waiting+' in cooldown · '+latest.sent+' submitted.');
    if(ago>14*3600000 || ago< -300000)p.append(' Check the VPS timer and sender. The last receipt is outside the expected interval.');
  }
  box.append(p);
  if(passes?.length>1) {
    const details=document.createElement('details'),summary=document.createElement('summary');
    summary.textContent='Earlier VPS reports';
    details.append(summary);
    for(const pass of passes.slice(1)){
      const line=document.createElement('p');
      line.append(link(pass.when.slice(0,16).replace('T',' ')+' UTC',pass.url),' · '+
        pass.selected+' selected · '+pass.waiting+' in cooldown · '+pass.sent+' submitted.');
      const outcomes=pass.attempted.map(id=>projects[id]+' · '+pass.states[id]);
      if(outcomes.length)line.append(document.createElement('br'),outcomes.join(' / '));
      details.append(line);
    }
    box.append(details);
  }
}

export function showSources(rows, status, list, link, passes) {
  const counts = {passed:0, failed:0, active:0, other:0, quiet:0, unavailable:0};
  for (const row of rows) {
    counts[row.state]++;
    const li = document.createElement('li');
    li.append(link(projects[row.repo],web(row.repo)+'workflows/'+workflow));
    if(passes?.[0]?.states[row.repo]){
      li.append(' · VPS · '+passes[0].states[row.repo]);
      // A quiet follow-up pass must not obscure a recent refusal or timeout.
      const last=passes.find(pass=>pass.attempted.includes(row.repo));
      if(last && last!==passes[0]){
        const when=last.when.slice(0,16).replace('T',' ')+' UTC';
        li.append(' · ',link('Last attempt '+when,last.url),' · '+last.states[row.repo]);
      }
    }
    li.append(' · Receiver · '+row.label);
    if (row.url) li.append(' · ',link('Requested '+row.when,row.url));
    list.append(li);
  }
  status.textContent = 'Latest run per project · '+counts.passed+' succeeded · '+counts.failed+' failed · '+
    counts.active+' active'+(counts.other?' · '+counts.other+' other outcomes':'')+' · '+
    counts.quiet+' without runs · '+counts.unavailable+' unavailable';
}
