// One public metadata request per receiver. Never forward an owner session,
// dispatch evidence, workflow inputs, or run logs to the history panel.
const projects = {
  abusepulse: 'AbusePulse',
  bikecounts: 'Bike Counts',
  carecompass: 'Care Compass',
  gamblingregulatorwatch: 'Gambling Regulator Watch',
  langleychanges: 'Langley Changes',
  recallradar: 'Recall Radar',
  schoolcompass: 'School Compass'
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

export function showSources(rows, status, list, link) {
  const counts = {passed:0, failed:0, active:0, other:0, quiet:0, unavailable:0};
  for (const row of rows) {
    counts[row.state]++;
    const li = document.createElement('li');
    li.append(link(projects[row.repo],web(row.repo)+'workflows/'+workflow), ' · '+row.label);
    if (row.url) li.append(' · ',link('Requested '+row.when,row.url));
    list.append(li);
  }
  status.textContent = 'Latest run per project · '+counts.passed+' succeeded · '+counts.failed+' failed · '+
    counts.active+' active'+(counts.other?' · '+counts.other+' other outcomes':'')+' · '+
    counts.quiet+' without runs · '+counts.unavailable+' unavailable';
}
