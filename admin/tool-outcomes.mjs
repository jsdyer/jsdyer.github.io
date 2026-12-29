import {bytes} from './edge-model.mjs';
import {catalogueLink,verificationLink} from './tool-link.mjs';
import {ownerFetch} from './session.mjs';
import {renderScheduleInsights} from './schedule-insights.mjs';
import {elapsed} from './report-time.mjs';
const reportUrl = 'https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/collector-outcomes.json';
const reportApi = 'https://api.github.com/repos/jsdyer/jsdyer.github.io/contents/collector-outcomes.json?ref=collector-outcomes-log';
const statuses = {attention:'Needs attention', running:'Running', limited:'Limited verification', workflow_only:'Workflow-only check', checked:'Checks passed'};
const outputs = {recent:'Published check is recent', stale:'Published check is overdue', unavailable:'Published check unavailable', invalid:'Invalid published timestamp', not_configured:'Workflow-only target; no dataset output expected'};
const time = value => value ? value.replace('T', ' ').replace(/\.\d+(?=Z)/, '').replace('Z', ' UTC') : 'Not observed';
const readable = value => String(value || 'unknown').replaceAll('_', ' ');

export function validateReport(data) {
  if (data?.version !== 1 || !Number.isFinite(Date.parse(data.checked_at)) || !Array.isArray(data.rows) || !data.rows.length || data.rows.length > 1000) throw Error('The outcome report has an unsupported format.');
  const keys = new Set();
  for (const row of data.rows) {
    if (!/^jsdyer\/[A-Za-z0-9][A-Za-z0-9_.-]*$/.test(row.repo) || !/^[\w.-]+\.ya?ml$/.test(row.workflow) || !Object.hasOwn(statuses, row.status) || !Object.hasOwn(outputs, row.output?.status) || !Array.isArray(row.output.checks) || !row.execution || !Array.isArray(row.counts) || !Array.isArray(row.titles) || !row.titles.every(x=>typeof x==='string') || !Array.isArray(row.reasons) || !row.reasons.every(x=>typeof x==='string')) throw Error('The outcome report contains an invalid tool result.');
    const jobs=row.execution.failed_jobs;
    if(jobs!==undefined && (!Array.isArray(jobs)||!jobs.every(j=>Number.isSafeInteger(j?.id)&&j.id>0&&
        (j.reviewed===undefined||typeof j.reviewed==='string')&&
        (j.http_codes===undefined||Array.isArray(j.http_codes)&&j.http_codes.every(c=>/^[45]\d\d$/.test(c))))))throw Error('The outcome report contains invalid job evidence.');
    for(const check of row.output.checks)if(typeof check.label!=='string'||typeof check.url!=='string'||(check.timestamp&&!Number.isFinite(Date.parse(check.timestamp))))throw Error('The outcome report contains invalid published evidence.');
    for(const count of row.counts)if(typeof count.label!=='string'||(!count.error&&(!Number.isSafeInteger(count.value)||count.value<0||typeof count.unit!=='string')))throw Error('The outcome report contains an invalid record count.');
    for(const run of [row.execution.latest,row.execution.latest_refresh,row.execution.latest_collection,row.execution.unreadable_step_run,row.execution.incomplete_due_check?.run])if(run&&(!Number.isSafeInteger(run.id)||run.id<1||!Number.isFinite(Date.parse(run.at))))throw Error('The outcome report contains an invalid workflow run.');
    if (row.output.sources && (!Array.isArray(row.output.sources) || row.output.sources.length > 50 || !row.output.sources.every(x => typeof x.name === 'string' && ['ok','failed'].includes(x.status) && typeof x.detail === 'string'))) throw Error('The outcome report contains invalid source results.');
    const key = row.repo + '/' + row.workflow;
    if (keys.has(key)) throw Error('The outcome report repeats a workflow.');
    keys.add(key);
  }
  return data;
}

export function reportAge(report, now=Date.now()) {
  const seconds = (now - Date.parse(report.checked_at)) / 1000;
  return seconds < -300 ? 'future' : seconds > 10800 ? 'stale' : 'recent';
}

// A missed run still needs checking, but a current capture gives readers
// useful data. Keep these rows below confirmed failures in the review queue.
export function lateOnly(row) {
  return row.status==='attention' && row.output?.status==='recent' && row.execution?.due_unobserved===true &&
    !refreshAfterDue(row.execution) &&
    row.reasons?.length===1 && row.reasons[0].startsWith('No scheduled/manual run observed');
}

function refreshAfterDue(execution) {
  // Older saved reports used the same flag for missing runs and missing steps.
  return execution.refresh_since_due ?? (Date.parse(execution.latest_refresh?.at) >= Date.parse(execution.due_at));
}

const failedRun = row => row.execution.latest?.conclusion === 'failure';

// Each review item has one primary reason. Keep the underlying GitHub and
// publication statuses independently visible, including simultaneous problems.
export const reviewKinds={
  inspect:'Inspect the run', source:'Source trouble', retained:'Older copies in use',
  proof:'Verification limited', delay:'Late, data still recent'
};
export function diagnosis(row) {
  const e=row.execution||{},o=row.output||{},r=row.reasons||[];
  const step=e.failed_steps?.join(', ')||e.latest_step_check?.steps?.find(x=>x.conclusion==='failure')?.name;
  const job=e.failed_jobs?.find(x=>x.reviewed)||e.failed_jobs?.find(x=>x.http_codes?.length);
  const details=job?.reviewed||'';
  const ports=o.port_coverage||{};
  const kept=[...(o.retained_areas||[]),...(ports.retained||[])];
  const issue=(kind,why,next)=>({kind,why,next});
  if(!['attention','limited'].includes(row.status))return issue('',r[0]||'','');
  if(lateOnly(row))return issue('delay','No run was seen for the due time. The published check is still recent.',
    'Allow time for GitHub or the watchdog. Reload the report before starting another run.');
  if(e.error||e.step_read_error||e.state && e.state!=='active'||o.source_status_error)
    return issue('inspect',r.join(' ')||'Monitoring could not confirm the result.',
      'Check workflow access and the published status file. The source may still be working.');
  if(row.status==='attention' && (kept.length||ports.unavailable?.length)){
    const missing=ports.unavailable?.length?'No readable schedule for '+ports.unavailable.join(', ')+'. ':'';
    return issue('retained',missing+(kept.length?'Earlier copies remain online for '+kept.join(', ')+'.':''),
      'Check the affected dates. Compare the official source if the next update keeps the same copies.');
  }
  if(row.status==='limited'){
    if(o.blocked_retries?.length)return issue('proof',o.blocked_retries.length+' blocked retries used earlier verified readings.',
      'Use the individual reading times below. A successful retry of the workflow can reuse those readings.');
    return issue('proof',r[0]||'The last check could not verify every step.',
      'Compare the collection steps and published dates before retrying.');
  }
  const failedSources=o.sources?.filter(s=>s.status==='failed')||[];
  if(failedSources.length)return issue('source',failedSources.map(s=>s.name+' — '+s.detail).join(' · '),
    'Compare the affected sources and their last successful dates with the next report.');
  if(details||job?.http_codes?.length){
    const why=details||'The failed job reported HTTP '+job.http_codes.join(', ')+'. '+(step||'');
    const next=/403/.test(why)?'Check access if denials continue. A separate download can update the site while GitHub remains blocked.':
      /HTTP 5\d\d|timed out/i.test(why)?'Compare the next run and check the reported service if this repeats.':
      'Check the original file or page if this repeats. Keep validation in place until the source is complete.';
    return issue(details?'source':'inspect',why,next);
  }
  if(step && /deploy|publish pages|upload artifact/i.test(step))return issue('inspect','Publication step failed · '+step,
    'Check whether collection finished and the saved build can be published again.');
  if(step && /test|browser|build|lint/i.test(step))return issue('inspect','Application check failed · '+step,
    'Inspect the failing test or build before retrying publication.');
  if(step)return issue('inspect','Failed step · '+step,
    'Open the failed job for the exact error. The step name alone cannot establish the cause.');
  if(o.status==='stale')return issue('inspect','A published check is past its expected age.',
    'Compare the last collection with the live dates to see which source or deployment is behind.');
  return issue('inspect',r[0]||'Check the last run and the published dates.',
    'Open the run and compare its result with what is online.');
}

export function reviewCounts(rows) {
  const counts=Object.fromEntries(Object.keys(reviewKinds).map(k=>[k,0]));
  for(const r of rows){const kind=diagnosis(r).kind;if(kind)counts[kind]++;}
  return counts;
}

export function outcomeSummary(rows) {
  const count = key => rows.filter(row => row.status === key).length;
  const failed = rows.filter(failedRun).length;
  return count('checked')+' passed · '+count('workflow_only')+' workflow only · '+count('running')+' running. '+
    'Latest GitHub run failed for '+failed+' of '+rows.length+' workflows.';
}

export function matchingOutcomes(rows, filter, query) {
  const q = query.trim().toLocaleLowerCase('en-CA');
  return rows.filter(row => (!filter || (filter.startsWith('reason-') ? diagnosis(row).kind===filter.slice(7) : filter==='failed' ? failedRun(row) : filter==='late' ? lateOnly(row) : filter==='issues' ? row.status==='attention' && !lateOnly(row) : filter==='review' ? ['attention','limited'].includes(row.status) : row.status === filter)) &&
    (!q || [row.repo,row.workflow,...row.titles,...row.reasons,...(row.execution.failed_steps||[]),
      ...Object.values(diagnosis(row)),...row.output.checks.map(x=>x.label),
      ...(row.output.paused_sources||[]).map(p=>p.name+' checks paused'),
      ...(row.output.blocked_retries||[]).map(x=>x.name),...(row.output.older_checks||[])].join(' ').toLocaleLowerCase('en-CA').includes(q)))
    .sort((a,b) => a.repo.localeCompare(b.repo) || a.workflow.localeCompare(b.workflow));
}

function node(tag, text) { const n=document.createElement(tag); if (text !== undefined) n.textContent=text; return n; }
function link(text, href) { const a=node('a',text); a.href=href; a.target='_blank'; a.rel='noopener noreferrer'; return a; }
function evidenceURL(url) { try {const u=new URL(url);return u.protocol==='https:' && ['coolcode.ca','raw.githubusercontent.com'].includes(u.hostname) && !u.username && !u.password ? u.href : null;} catch {return null;} }
function workflowURL(row) { return 'https://github.com/' + row.repo + '/actions/workflows/' + row.workflow; }
function addRun(root, label, run, repo) {
  const p=node('p', label + ': ');
  if (!run || !Number.isSafeInteger(run.id) || run.id < 1) p.append('Not found in the last 20 runs.');
  else p.append(link(readable(run.conclusion || run.status), 'https://github.com/' + repo + '/actions/runs/' + run.id), ' · ' + readable(run.event) + ' · ' + time(run.at));
  root.append(p);
}

function addFederalReceipt(output, row) {
  const receipt=row.output.federal_export_receipt;
  if (!receipt || row.repo!=='jsdyer/lobbytrail' || row.workflow!=='refresh.yml') return;
  const methods={'independent-https':'Independent HTTPS source check','independent-file-import':'Independent file import',
    'github-actions-https':'GitHub Actions HTTPS source check','github-actions-file-import':'GitHub Actions file import'};
  if (receipt.status!=='verified' || !Object.hasOwn(methods,receipt.method) || !Number.isFinite(Date.parse(receipt.checked_at))
      || !/^\d{4}-\d{2}-\d{2}$/.test(receipt.source_date) || !/^[0-9a-f]{40}$/.test(receipt.manifest_commit)
      || !/^[0-9a-f]{64}$/.test(receipt.source_sha256) || !Number.isSafeInteger(receipt.reports) || receipt.reports<1
      || !Number.isSafeInteger(receipt.organizations) || receipt.organizations<1) {
    output.append(node('p',receipt.status==='unavailable'?'Federal export receipt could not be read.':'Federal export receipt could not be verified against the published edition and saved manifest.'));
    return;
  }
  output.append(node('p',methods[receipt.method]+' completed '+time(receipt.checked_at)+'. Federal export dated '+receipt.source_date+
    ' · '+receipt.reports.toLocaleString('en-CA')+' reports · '+receipt.organizations.toLocaleString('en-CA')+' organizations.'));
  const failedAt=row.execution.collection_failed_at;
  if (receipt.method==='independent-https' && row.execution.collection_result==='failure' && Number.isFinite(Date.parse(failedAt))) {
    const comparison=Date.parse(receipt.checked_at)-Date.parse(failedAt);
    const order=comparison>0?'after':comparison<0?'before':'at the same time as';
    output.append(node('p','The independent check finished '+order+' the failed hosted collection step ('+time(failedAt)+').'));
  }
  const evidence=node('p');
  evidence.append(link('Official source ZIP','https://lobbycanada.gc.ca/media/mqbbmaqk/communications_ocl_cal.zip'),' · ',
    link('Published receipt','https://coolcode.ca/lobbytrail/source-receipt.json'),' · ',
    link('Matching saved manifest','https://github.com/jsdyer/lobbytrail/blob/'+receipt.manifest_commit+'/data/seed/manifest.json'));
  output.append(evidence);
}

export function renderOutcome(row, catalog=[]) {
  const tr=node('tr');
  const tool=node('th'); tool.scope='row';
  const names=node('span');
  const matches=catalog.filter(t=>t.access==='browser' && t.source?.split('/').slice(0,5).join('/')==='https://github.com/'+row.repo);
  (row.titles.length ? row.titles : [row.repo.split('/')[1]]).forEach((title,i)=>{
    if(i) names.append(' / ');
    const entry=matches.find(t=>t.title===title) || (matches.length===1 && row.titles.length<=1 ? matches[0] : null);
    names.append(catalogueLink(entry,title));
  });
  tool.append(names,node('p',row.repo));
  for(const entry of matches)if(row.tool_ids?.includes(entry.id)){
    const map=verificationLink(entry);
    if(map){
      if(matches.length>1)map.textContent+=' · '+entry.title;
      const p=node('p');p.append(map);tool.append(p);
    }
  }
  const execution=node('td');
  execution.append(link(row.workflow,workflowURL(row)));
  if (row.execution.state && row.execution.state !== 'active') execution.append(node('p', 'Workflow ' + readable(row.execution.state)));
  if (row.execution.error) execution.append(node('p','Could not inspect workflow: ' + readable(row.execution.error)));
  for (const step of row.execution.failed_steps || []) execution.append(node('p','Failed step: '+step));
  addRun(execution,'Latest run',row.execution.latest,row.repo);
  const deployed=row.execution.passed_deploy_job;
  if(Number.isSafeInteger(deployed)&&deployed>0&&row.execution.latest?.id){
    const p=node('p');
    p.append(link('Deploy job passed ↗','https://github.com/'+row.repo+'/actions/runs/'+row.execution.latest.id+'/job/'+deployed),
      '. Another part of this workflow failed. Check the dates for each source.');
    execution.append(p);
  }
  for(const job of row.execution.failed_jobs||[]){
    if(Number.isSafeInteger(job.id)&&job.id>0&&row.execution.latest?.id)
      execution.append(link('Open failed job ↗','https://github.com/'+row.repo+'/actions/runs/'+row.execution.latest.id+'/job/'+job.id));
  }
  const extra=node('details');extra.append(node('summary','Run details'));
  if (Number.isFinite(Date.parse(row.execution.next_schedule))) {
    const next=node('p','Next scheduled time at last check · '+time(row.execution.next_schedule));
    if (['attention','limited'].includes(row.status)) execution.append(next);
    else extra.append(next);
  }
  addRun(extra,'Scheduled/manual run',row.execution.latest_refresh,row.repo);
  const reviewed=row.execution.latest_step_check;
  if(reviewed?.no_sample) execution.append(node('p','No new M-Lab sample was saved. A preview or a day already on file can skip the record job. The published date stays with the last recorded sample.'));
  if(reviewed) {
    extra.append(node('p',(row.repo==='jsdyer/lastmilepercentile' && row.workflow==='nightly.yml'?'Sample jobs':'Reviewed steps')+' in the latest run · '+readable(reviewed.status)));
    const steps=node('ul');
    for(const step of reviewed.steps || [])steps.append(node('li',step.name+' · '+readable(step.conclusion)));
    if(reviewed.refresh_job_skipped)steps.append(node('li','Refresh job · skipped'));
    for(const name of reviewed.missing_steps || [])steps.append(node('li',name+' · no matching step'));
    if(steps.children.length)extra.append(steps);
  }
  if(row.execution.latest_collection && row.execution.latest_collection.id !== row.execution.latest_refresh?.id)addRun(extra,reviewed?.no_sample && row.execution.collection_result==='success'?'Last recorded sample':row.output.status==='not_configured'?'Verified check steps':'Verified collection steps',row.execution.latest_collection,row.repo);
  const unreadable=row.execution.unreadable_step_run;
  if(unreadable && unreadable.id!==row.execution.latest?.id && unreadable.id!==row.execution.latest_refresh?.id)addRun(extra,'Run with unreadable check steps',unreadable,row.repo);
  if(row.observed_at)extra.append(node('p','Workflow checked '+time(row.observed_at)));
  if(extra.children.length>1)execution.append(extra);
  const incomplete=row.execution.incomplete_due_check;
  if (incomplete?.run) {
    if(incomplete.run.id!==row.execution.latest?.id)addRun(execution,'Run with incomplete evidence',incomplete.run,row.repo);
    execution.append(node('p','Scheduled check · '+time(row.execution.due_at)));
    if(row.status==='attention' && incomplete.missing_steps?.length)
      execution.append(node('p','Steps missing from that run · '+incomplete.missing_steps.join(', ')));
  } else if (row.execution.due_unobserved) {
    const label=refreshAfterDue(row.execution) ? 'Collection unconfirmed since ' :
      'No '+(row.output.status==='not_configured'?'':'scheduled/manual ')+'run observed since ';
    execution.append(node('p',label + time(row.execution.due_at)));
  }
  const output=node('td'); output.append(node('strong',outputs[row.output.status]));
  const alerts = [];
  for (const check of row.output.checks) {
    if (check.status === 'stale') {
      const date = check.precision === 'date' ? check.timestamp?.slice(0,10) : check.timestamp;
      alerts.push(check.label+' · Last checked '+time(date));
    } else if (check.status === 'error' || check.status === 'future_timestamp') {
      alerts.push(check.label+' · '+readable(check.error || check.status));
    }
  }
  if (row.repo === 'jsdyer/abusepulse' && row.execution.latest?.conclusion === 'failure') {
    const checked = row.output.checks.find(check => check.status === 'fresh' && check.timestamp);
    if (checked) alerts.push('The published CRTC check is dated '+checked.timestamp.slice(0,10)+'. The latest GitHub workflow failed.');
  }

  if (row.output.note) output.append(node('p',row.output.note));
  for (const check of row.output.checks) {
    const p=node('p'); const url=evidenceURL(check.url);
    p.append(url ? link(check.label,url) : node('span',check.label));
    p.append(' · ' + (check.timestamp ? time(check.precision==='date' ? check.timestamp.slice(0,10) : check.timestamp) : readable(check.error || check.status)));
    if (check.precision==='date') p.append(' (date only)');
    if (check.reuse) p.append(' · '+check.reuse);
    if (check.cached && check.read_at) p.append(' · metadata last read ' + time(check.read_at));
    if (Number.isFinite(check.max_age_seconds)) p.append(' · allowed age ' + (check.max_age_seconds >= 86400 ? Math.round(check.max_age_seconds/86400*10)/10 + ' days' : Math.round(check.max_age_seconds/3600*10)/10 + ' hours'));
    output.append(p);
  }
  for(const source of row.output.sources || [])if(source.status!=='ok')output.append(node('p','Source '+source.name+': '+source.detail));
  if (row.output.same_day_checks?.length) output.append(node('p',
    row.output.same_day_checks.join(', ')+' · The collection and save steps passed. The live status file matches GitHub. This collector keeps the earlier time when records are unchanged on the same UTC day.'));
  if (row.output.run_alignment==='permitted_cache') {
    const window=row.output.cache_max_age_seconds;
    output.append(node('p',Number.isFinite(window)?
      'The saved snapshot was within the permitted '+Math.round(window/3600*10)/10+'-hour cache window when the run started. This does not claim a new download.':
      'The earlier readings fall within the collection rules shown above. Their original check times still apply.'));
  }
  else if (row.output.run_alignment==='mixed') output.append(node('p','These source checks still carry an earlier timestamp: '+(row.output.older_checks || []).join(', ')+'. Other timestamped checks aligned with the run or its permitted cache.'));
  else if (row.output.run_alignment==='predates_success') {
    const start=row.execution.collection_started_at || row.execution.latest_collection?.at || row.execution.latest_refresh?.at;
    output.append(node('p','The published check is earlier than the '+(row.execution.collection_started_at?'collection step':'run')+
      (start?' that started '+time(start):'')+'. The timestamp cannot confirm publication from this run.'));
  }
  else if (row.output.run_alignment==='date_only') output.append(node('p','Date-only evidence cannot identify the individual run that produced it.'));
  else if (row.output.run_alignment==='at_or_after_start') output.append(node('p','The published check falls within the five-minute timing tolerance or later. A timestamp alone cannot confirm a new download.'));
  if(row.output.port_coverage) {
    output.append(node('p','The published check uses the oldest available schedule. Ports awaiting publication are listed separately.'));
    for(const [key,label] of [['ok','Updated'],['retained','Earlier schedules'],['unavailable','Unavailable to the collector'],['pending','Awaiting publication']]) {
      const ports=row.output.port_coverage[key];
      if(ports?.length)output.append(node('p',label+' · '+ports.join(', ')));
    }
  }
  for (const count of row.counts) output.append(node('p',count.error ? count.label + ': count unavailable' : count.label + ': ' + count.value.toLocaleString('en-CA') + ' ' + count.unit + (count.read_at ? ' · read ' + time(count.read_at) : '')));
  addFederalReceipt(output,row);
  if(output.children.length>1) {
    const evidence=node('details');
    evidence.append(node('summary','Dates, counts and evidence'),...Array.from(output.children).slice(1));
    output.append(evidence);
  }
  // Keep the specific overdue source visible even when the full evidence is closed.
  for (const alert of alerts.reverse()) output.firstElementChild.after(node('p',alert));
  const result=node('td'),d=diagnosis(row);
  if(d.kind){
    tr.dataset.kind=d.kind;
    const badge=node('strong',reviewKinds[d.kind]);badge.className='signal';
    result.append(badge,node('p',d.why));
    const next=node('p',d.next);next.className='advice';result.append(next);
    const reasons=row.reasons.filter(x=>x!==d.why);
    if(reasons.length){
      const notes=node('details');notes.append(node('summary',statuses[row.status]+' · report notes'));
      for(const reason of reasons)notes.append(node('p',reason));
      result.append(notes);
    }
    const dated=row.output.checks.filter(x=>Number.isFinite(Date.parse(x.timestamp)))
      .sort((a,b)=>Date.parse(a.timestamp)-Date.parse(b.timestamp));
    if(dated.length && dated[0].status!=='stale'){
      const c=dated[0];
      output.firstElementChild.after(node('p',(dated.length>1?'Oldest check · ':'Checked ')+
        (c.precision==='date'?c.timestamp.slice(0,10):time(c.timestamp))));
    }
    if(row.status==='attention' && row.execution.latest?.conclusion==='failure' && !row.execution.failed_steps?.length && !row.execution.failed_jobs?.length)result.append(node('p','The report has no failed step details. Open the GitHub run to investigate.'));
  }else{
    result.append(node('strong',statuses[row.status]));
    for(const reason of row.reasons)result.append(node('p',reason));
  }
  for(const retry of row.output.blocked_retries || [])
    result.append(node('p',retry.name+' · Retry blocked · Last successful reading '+time(retry.checked)+'.'));
  for(const check of row.output.port_coverage?.targeted || []) {
    result.append(node('p',check.area+' · Schedule verified separately '+time(check.checked_at)+'. The latest collection kept that copy.'));
  }
  for(const p of row.output.paused_sources || []) {
    result.append(node('p',p.name+' · Checks paused since '+p.since+'. Last register check '+time(p.register_checked_at)+
      '. Last warning list check '+p.warnings_checked_at+'. Historical copies preserved.'));
  }
  if(row.output.retained_areas?.length || row.output.retained_checks?.length) {
    result.append(node('p','The latest check could not replace these records. The last verified copy stayed online. Other sources can still update.'));
    for(const check of row.output.retained_checks || []) {
      const direct=check.independent_checked_at;
      const label=row.repo==='jsdyer/waitatlas'?'Last successful collector check':direct===check.checked_at?'Independent full check':'Last full check';
      const note=node('p',check.area+' · '+label+' '+time(check.checked_at)+'.');
      if(direct && row.repo==='jsdyer/waitatlas')note.append(' An independent download matched the saved file on '+time(direct)+'.');
      else if(direct && direct!==check.checked_at)note.append(' Independent check '+time(direct)+'.');
      if(check.indexed_review_at)note.append(' Manual review of indexed copies · '+time(check.indexed_review_at)+'. The full check date stays unchanged.');
      if(check.partial_review_at)note.append(' Partial review · '+time(check.partial_review_at)+'. The full check date stays unchanged.');
      result.append(note);
    }
  }
  const receipt=row.output.federal_export_receipt;
  if(row.repo==='jsdyer/lobbytrail' && receipt?.status==='verified' && receipt.method==='independent-https' && Number.isFinite(Date.parse(receipt.checked_at))) {
    result.append(node('p','Independent download verified '+time(receipt.checked_at)+'. The GitHub runner is checked separately.'));
  }
  tr.dataset.status=row.status;
  tr.append(tool,result,execution,output);
  return tr;
}

export function transferReading(stats) {
  if(!stats||![stats.files,stats.body_bytes,stats.decoded_bytes].every(n=>Number.isSafeInteger(n)&&n>=0))return '';
  return stats.files.toLocaleString('en-CA')+' CoolCode metadata files · '+bytes(stats.body_bytes)+
    ' transferred · '+bytes(stats.decoded_bytes)+' after decompression';
}

export function renderOutcomeHistory(report) {
  const details=node('details');details.append(node('summary','Recent outcome observations'));
  const list=node('ol');
  for (const observation of (report.history || []).slice(0,24)) {
    const item=node('li',time(observation.checked_at));
    const transfer=transferReading(observation.read_transfer);
    if(transfer)item.append(node('p',transfer));
    if (observation.summary) item.append(node('p',Object.entries(statuses).map(([key,label])=>`${observation.summary[key] || 0} ${label.toLowerCase()}`).join(' · ')));
    const changes=node('ul');
    for (const change of observation.changes || []) {
      const before=change.before,after=change.after;
      const text=change.repo + ' · ' + change.workflow + ' · ' + readable(before?.status) + ' → ' + readable(after?.status);
      const details=[];
      for(const [key,label] of [['output','Published checks'],['latest_result','Latest run'],['refresh_result','Scheduled/manual run']])if(before?.[key]!==after?.[key])details.push(label+': '+readable(before?.[key])+' → '+readable(after?.[key]));
      if(after?.latest_id && (before?.latest_id!==after.latest_id || before?.latest_attempt!==after.latest_attempt))details.push('New workflow attempt: run '+after.latest_id+' · attempt '+(after.latest_attempt || 1)+' · '+readable(after.latest_result));
      const oldCounts=new Map((before?.counts||[]).map(c=>[c.label,c]));
      for(const count of after?.counts||[]){const old=oldCounts.get(count.label);if(old?.value!==count.value||old?.error!==count.error)details.push(count.label+': '+(old?.value??'unavailable')+' → '+(count.value??'unavailable'));}
      changes.append(node('li',text + (details.length ? ' · '+details.join(' · ') : before?.status===after?.status ? ' · verification details changed' : '')));
    }
    if (changes.childElementCount) item.append(changes);
    else item.append(node('p','No result or count changes recorded.'));
    list.append(item);
  }
  details.append(list); return details;
}

const observationRuns = 'https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml';
const dispatchUrl = 'https://api.github.com/repos/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml/dispatches';

export function snapshotDescription(report, now=Date.now()) {
  const age = reportAge(report,now);
  const stamp='Saved '+time(report.checked_at);
  if(age==='future')return stamp+'. The report time is ahead of this browser. Check the clock.';
  return stamp+' · '+elapsed(report.checked_at,now)+' old. Later runs are not included. '+
    (age==='stale'?'Overdue. The report is over 3 hours old, so current tool health is unknown.':'Scheduled hourly at 37 minutes past the hour. GitHub may delay it.');
}

export async function requestOutcomeCheck(session, fetcher=fetch) {
  if(!session?.token&&!session?.saved)throw Error('Sign in with a token that has Actions write access to jsdyer.github.io, or use Run workflow on GitHub.');
  const response=await ownerFetch(session,'/admin/saved/check',dispatchUrl, {method:'POST', credentials:'omit', redirect:'error', referrerPolicy:'no-referrer',
    signal:AbortSignal.any([session.signal,AbortSignal.timeout(20000)]),
    headers:{Accept:'application/vnd.github+json',Authorization:'Bearer '+session.token,'X-GitHub-Api-Version':'2026-03-10','Content-Type':'application/json'},
    body:JSON.stringify({ref:'main'})},fetcher);
  if(response.status===401){session.lock?.();throw Error('GitHub sign-in expired. Sign in again to request a check.');}
  if(response.status===403)throw Error('GitHub denied the request (403). Edit the token used to unlock this admin: include jsdyer/jsdyer.github.io and set repository Actions to Read and write. Save, lock this admin, sign in again and retry. The watchdog App is separate. You can also use Run workflow on GitHub.');
  if(response.status!==200 && response.status!==204)throw Error('GitHub did not accept the check request (HTTP '+response.status+'). Open Observation runs to investigate.');
  if(response.status===200){
    const receipt=await response.json();
    if(!Number.isSafeInteger(receipt?.workflow_run_id) || receipt.workflow_run_id<1)throw Error('GitHub returned an unexpected dispatch response. Check Observation runs before retrying.');
  }
  const serverTime=Date.parse(response.headers.get('Date'));
  return Number.isFinite(serverTime)?serverTime:Date.now();
}

export function includesFreshCheck(report, requestedAt) {
  return report?.read_mode==='fresh' && report.rows.length>0 && report.rows.every(row=>Number.isFinite(Date.parse(row.observed_at)) && Date.parse(row.observed_at)>=requestedAt);
}

export async function loadOutcomeReport(session, signal, fetcher=fetch) {
  // The raw branch URL can lag behind a completed report by several minutes.
  // Read the branch through GitHub's API; never send this credential to raw/CDN URLs.
  const headers={Accept:'application/vnd.github.raw+json','X-GitHub-Api-Version':'2026-03-10'};
  if(session?.token)headers.Authorization='Bearer '+session.token;
  const response=await ownerFetch(session,'/admin/saved/outcomes',reportApi+'&check='+Date.now(),{signal,headers,credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store'},fetcher);
  if(response.status===401){session.lock?.();throw Error('GitHub sign-in expired. Sign in again to load the report.');}
  if(!response.ok)throw Error(response.status===404?'The outcome report is unavailable. Open Observation runs to check publication.':'The current report could not be read from GitHub (HTTP '+response.status+'). Retry Load saved report; a cached copy has not been substituted.');
  return validateReport(await response.json());
}

export function initializeOutcomes(session,notify=()=>{},onFresh=()=>{},catalog=[],refreshNames=()=>{}) {
  // Use the session only for fixed GitHub API URLs, including public-report reads.
  const sessionSignal=session.signal;
  const panel=document.getElementById('outcomes-panel'), root=document.getElementById('outcomes-body');
  document.querySelectorAll('a[href="#outcomes"]').forEach(a=>a.addEventListener('click',()=>{panel.open=true;}));
  if(location.hash==='#outcomes')panel.open=true;
  return setup();
  function setup() {
    const toolbar=node('div');toolbar.className='stats-toolbar';
    const label=node('label','Results '), filter=node('select');filter.setAttribute('aria-label','Outcome results');
    for(const [value,text] of [['review','Needs review'],['failed','Latest GitHub run failed'],['issues','Problems beyond a late run'],['late','Late run, recent published check'],['attention','Failed, overdue or unreadable'],['','All workflows'],['limited','Limited verification'],['running','Running'],['workflow_only','Workflow-only checks'],['checked','Checks passed']])filter.add(new Option(text,value));
    for(const [key,label] of Object.entries(reviewKinds))filter.add(new Option(label,'reason-'+key));
    const labels=Array.from(filter.options,o=>o.textContent);
    label.append(filter);
    const searchLabel=node('label','Tool, source or error '),search=node('input');search.type='search';search.setAttribute('aria-label','Find tool outcome');searchLabel.append(search);
    const refresh=node('button','Load saved report');refresh.type='button';
    const check=node('button','Check GitHub now');check.type='button';toolbar.append(label,searchLabel,refresh,check);
    const status=node('p');status.setAttribute('role','status');
    const requested=node('p');requested.setAttribute('role','status');requested.className='outcome-request';
    const insights=node('div'),content=node('div'),history=node('div'),links=node('p');
    links.append(link('Download report JSON',reportUrl),' · ',link('Observation runs',observationRuns));
    const permissions=node('p','Check GitHub now needs Actions: Read and write on jsdyer/jsdyer.github.io for the token used to unlock this admin. Viewing the saved report does not. ');
    permissions.append(link('Edit fine-grained token permissions','https://github.com/settings/personal-access-tokens'),' · ',link('Run the check on GitHub',observationRuns));
    const help=node('details');help.append(node('summary','Permissions for requesting a new check'),permissions);
    const buckets=node('div');buckets.className='triage';
    for(const [key,label] of Object.entries({review:'All to review',...reviewKinds})){
      const button=node('button');button.type='button';button.value=key==='review'?key:'reason-'+key;
      button.append(node('span',label),node('b','–'));
      button.addEventListener('click',()=>{filter.value=button.value;search.value='';render();});
      buckets.append(button);
    }
    buckets.hidden=true;
    root.replaceChildren(status,insights,buckets,toolbar,requested,content,history,links,help);
    let report,request,timer,requestedAt,deadline,downloadUrl;
    const ageTimer=setInterval(()=>{if(panel.open && !refresh.disabled)describeReport();},60000);
    sessionSignal.addEventListener('abort',()=>{clearTimeout(timer);clearInterval(ageTimer);request?.abort();if(downloadUrl)URL.revokeObjectURL(downloadUrl);},{once:true});
    function describeReport() {
      if(!report)return;
      status.textContent=outcomeSummary(report.rows)+'\n'+snapshotDescription(report);
    }
    function render() {
      if(!report)return;
      describeReport();
      const rows=matchingOutcomes(report.rows,filter.value,search.value);
      buckets.hidden=false;
      const counts=reviewCounts(report.rows);
      for(const button of buckets.children){
        const key=button.value.slice(7);
        button.querySelector('b').textContent=button.value==='review'?Object.values(counts).reduce((a,b)=>a+b,0):counts[key];
        button.setAttribute('aria-pressed',String(filter.value===button.value));
      }
      const rank=row=>Object.keys(reviewKinds).indexOf(diagnosis(row).kind);
      if(['review','attention'].includes(filter.value))rows.sort((a,b)=>rank(a)-rank(b));
      content.replaceChildren();
      if(!rows.length){content.append(node('p','No workflows match this filter.'));return;}
      const table=node('table');table.tabIndex=0;table.setAttribute('aria-label','Workflow and published-output comparison');table.append(node('caption','Showing '+rows.length+' of '+report.rows.length+' workflows · '+labels[filter.selectedIndex]+' · Results observed at the report time'));
      const head=node('thead'),headers=node('tr');for(const text of ['Tool','What happened and what to do','GitHub run','What is online']){const th=node('th',text);th.scope='col';headers.append(th);}head.append(headers);table.append(head);
      const body=node('tbody');for(const row of rows)body.append(renderOutcome(row,catalog));table.append(body);content.append(table);
    }
    async function load() {
      request?.abort();request=new AbortController();
      const signal=AbortSignal.any([request.signal,sessionSignal,AbortSignal.timeout(20000)]);
      refresh.disabled=true;status.textContent='Loading the latest saved outcome report…';
      try {
        const [next]=await Promise.all([loadOutcomeReport(session,signal),refreshNames()]);if(signal.aborted)return;report=next;notify(report);
        Array.from(filter.options).forEach((o,i)=>{o.textContent=labels[i]+' ('+matchingOutcomes(report.rows,o.value,'').length+')';});
        if(downloadUrl)URL.revokeObjectURL(downloadUrl);
        downloadUrl=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
        const download=links.querySelector('a');download.href=downloadUrl;download.download='coolcode-collector-outcomes.json';
        renderScheduleInsights(insights,report);
        const transfer=transferReading(report.read_transfer);
        if(transfer) {
          const info=node('details');
          info.append(node('summary',transfer),node('p','Last service check only. Counts the downloaded response bodies that the workflow and integrity checks successfully parsed. Shared downloads count once. Excludes headers, failed reads, HTML, third-party sources and browser tests. See Recent outcome observations below for earlier runs.'));
          insights.append(info);
        }
        history.replaceChildren(renderOutcomeHistory(report));render();
        if(requestedAt!==undefined && includesFreshCheck(report,requestedAt)) {
          requested.textContent='A fresh check has finished. The table now shows the new saved report.';
          requestedAt=undefined;clearTimeout(timer);check.disabled=false;onFresh();
        }
      } catch(error) {if(!signal.aborted || error.name==='TimeoutError'){content.replaceChildren();insights.replaceChildren();history.replaceChildren();buckets.hidden=true;report=null;notify(null);Array.from(filter.options).forEach((o,i)=>{o.textContent=labels[i];});status.textContent=error.name==='TimeoutError'?'Outcome report request timed out; retry or open the observation runs.':error.message;}}
      finally {if(!sessionSignal.aborted)refresh.disabled=false;}
    }
    async function poll() {
      if(sessionSignal.aborted || requestedAt===undefined)return;
      if(Date.now()>=deadline){requested.textContent='A fresh report has not arrived yet. GitHub may still have it queued or running; open Observation runs for progress, then load the saved report.';requestedAt=undefined;check.disabled=false;return;}
      if(panel.open)await load();
      if(requestedAt!==undefined)timer=setTimeout(poll,20000);
    }
    check.addEventListener('click',async()=>{
      check.disabled=true;requested.textContent='Requesting a new report from GitHub…';
      try {
        requestedAt=await requestOutcomeCheck(session);deadline=Date.now()+15*60000;
        requested.textContent='GitHub accepted the request. Waiting for the new report; the table still shows the saved snapshot. This checks results and published metadata; it does not retry collectors.';
        timer=setTimeout(poll,20000);
      } catch(error) {if(!sessionSignal.aborted){requested.textContent=error.message;check.disabled=false;}}
    });
    filter.addEventListener('change',render);search.addEventListener('input',render);refresh.addEventListener('click',load);
    document.querySelector('[data-source="outcomes"]')?.addEventListener('click',()=>{filter.value='review';search.value='';render();});
    load();
    return load;
  }
}
