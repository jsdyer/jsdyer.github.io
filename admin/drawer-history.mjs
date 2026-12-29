// The public site contains only this reader. History lives in the private admin repository.
import {ownerFetch} from './session.mjs';
import {number} from './drawer-model.mjs';

const report = 'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/drawer-history.json?ref=main';
const DAY = 86400000;
const iso = ms => new Date(ms).toISOString().slice(0,10);
const count = n => Number.isSafeInteger(n) && n >= 0;
const sum = values => values.reduce((a,b)=>a+b,0);
const signed = n => (n>0?'+':'')+number(n);
const check = ok => { if (!ok) throw Error('The private history did not reconcile. Check the latest collection run.'); };
function dates(entries,last) {
  check(entries && typeof entries==='object' && !Array.isArray(entries));
  const keys=Object.keys(entries).sort();
  check(keys.every(k=>/^\d{4}-\d\d-\d\d$/.test(k) && k>='1970-01-01' && k<=last &&
    Number.isFinite(Date.parse(k)) && iso(Date.parse(k))===k && entries[k]));
  return keys;
}

export async function loadHistory(session, signal, fetcher=fetch) {
  const response=await ownerFetch(session,'/admin/saved/drawer-history',report,{
    method:'GET', credentials:'omit', cache:'no-store', redirect:'error', referrerPolicy:'no-referrer',
    headers:{Accept:'application/vnd.github.raw+json',Authorization:'Bearer '+session.token},
    signal:AbortSignal.any([session.signal,signal,AbortSignal.timeout(20000)]),
  },fetcher);
  if (response.status===401) throw Object.assign(Error('Sign in again.'),{status:401});
  if ([403,404].includes(response.status))
    throw Error('History needs Contents read access to jsdyer/coolcode-admin. Check the owner token and the latest private collection run, then refresh.');
  if (!response.ok) throw Error('Could not read the private history. Try refreshing later.');
  return response.json();
}

const row = (label,value,partial=false) => ({label,value,partial});
const bySize = (a,b) => b.value-a.value || a.label.localeCompare(b.label);
const peak = rows => rows.reduce((a,b)=>!a || b.value>a.value ? b : a,null);
function growth(catalogue, keys, last) {
  const rows=[];
  let tools;
  for (let ms=Date.parse(keys[0]);ms<=Date.parse(last);ms+=DAY) {
    const day=iso(ms);
    if (Object.hasOwn(catalogue,day)) tools=catalogue[day].tools;
    if (tools===null) rows.length=0; // Never join two runs across a missing catalogue.
    else {
      check(count(tools));
      rows.push(row(day,tools,day===last));
    }
  }
  const first=rows[0], end=rows.at(-1);
  check(end);
  const net=end.value-first.value;
  const changes=rows.slice(1).map((r,i)=>row(r.label,r.value-rows[i].value,r.partial));
  const best=peak(changes.filter(r=>!r.partial));
  const pace=changes.length ? 'The catalogue '+(net<0?'lost':'gained')+' a net '+number(Math.abs(net))+
    ' listings since '+first.label+' ('+signed(net/changes.length)+' per day).':'This is the first recorded day.';
  const milestoneStep=10**Math.max(0,Math.floor(Math.log10(Math.max(1,peak(rows).value))));
  const milestones=[];
  for (let target=milestoneStep;target<=peak(rows).value;target+=milestoneStep) {
    const index=rows.findIndex(r=>r.value>=target);
    if (index>0) milestones.push({target,index});
  }
  return {id:'growth',tab:'Tool growth',label:'Total listings',type:'time',unit:'listings',rows,line:true,milestones,
    title:number(first.value)+' to '+number(end.value)+' listings',
    insight:pace+(best?.value>0?' The biggest jump was '+signed(best.value)+' on '+best.label+' among completed days.':''),
    choices:changes.length?[{label:'Daily net change',unit:'net listings',rows:changes,type:'time',id:'changes',
      title:'What changed from one day to the next?',
      insight:'Each bar subtracts the previous day’s closing count. A removal can offset an addition. The first saved day supplies the baseline.'}]:[]};
}

function activity(calendar, first, last, days) {
  const start=Math.max(Date.parse(first),Date.parse(last)-(days||Infinity)*DAY);
  const entries=[];
  for (let ms=start;ms<=Date.parse(last);ms+=DAY) {
    const label=iso(ms);
    const item=calendar[label]||{commits:0,bot:0,active:0,merges:0};
    entries.push({...item,label,unmarked:item.commits-item.bot});
  }
  function series(key,label,title,unit,note) {
    const rows=entries.map(r=>row(r.label,r[key],r.label===last));
    const closed=rows.slice(0,-1), best=peak(closed);
    let insight='The latest date is still in progress.';
    if (best) {
      const total=sum(closed.map(r=>r.value));
      insight=number(total/closed.length)+' per day across '+number(closed.length)+' completed UTC dates, including quiet days.'+
        (best.value?' Peak of '+number(best.value)+' on '+best.label+'.':'');
    }
    return {id:key,label,title,unit,type:'time',rows,insight:insight+' '+note};
  }
  const closed=entries.slice(0,-1);
  const bots=sum(closed.map(r=>r.bot)), total=sum(closed.map(r=>r.commits));
  const note=total ? number(bots*100/total)+'% of those commits carry a bot marker.' : '';
  const commits=series('commits','All commits','How many commits landed each day?','commits',note);
  commits.tab='Commits/day';
  commits.choices=[
    series('unmarked','Without bot marker','Commits without a bot marker','commits','Automation can also use an unmarked account.'),
    series('bot','Bot-marked','Commits with a bot marker','commits','Only GitHub authors with the [bot] marker count here.'),
    series('merges','Merges','How often are branches merged?','merges','A merge has at least two parents.'),
  ];
  return [commits,{...series('active','Active repos','How many repositories changed each day?','repos',
    'Each repository counts once on a date with any commits.'),tab:'Active repos'}];
}

function readings(snapshots, keys) {
  const series=[];
  for (const [key,label,unit] of [
    ['code','Lines of code','lines'],['files','Source files','files'],['tests','Test lines','lines'],
    ['measured','Repositories','repositories'],['facts','Facts','facts'],['feed','Feed cards','cards'],
    ['pageviews','Lifetime views','views'],['stars','Stars','stars'],['forks','Forks','forks']
  ]) {
    const rows=keys.filter(d=>count(snapshots[d][key])).map(d=>row(d,snapshots[d][key]));
    if (!rows.length) continue;
    const first=rows[0], end=rows.at(-1);
    series.push({id:'reading-'+key,type:'time',rows,unit,label,title:label+' over time',
      insight:(rows.length===1?'First measurement on '+first.label+'. Future scans will build this chart.':
        signed(end.value-first.value)+' '+unit+' since '+first.label+' across '+number(rows.length)+' readings.')+
        ' Each bar is a saved observation. Missing dates are skipped.'+
        (key==='pageviews'?' For daily traffic, open Website.':'')});
  }
  check(series.length);
  return {...series[0],tab:'Snapshots',choices:series.slice(1)};
}

export function historyModel(data, days=30, now=Date.now()) {
  check(data?.schema===1 && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(data.observed) &&
    Number.isFinite(Date.parse(data.observed)) && [0,7,30,90,365].includes(days));
  const {observed,totals:t,calendar,catalogue,languages,snapshots}=data, last=observed.slice(0,10);
  check(t && count(t.expected) && t.expected>0 && count(t.measured) && t.measured<=t.expected);
  if (t.measured<t.expected) throw Error('Incomplete scan · '+number(t.measured)+' of '+number(t.expected)+
    ' repositories checked. Waiting for a complete reading before showing totals.');
  const timeline=dates(calendar,last), listings=dates(catalogue,last), saved=dates(snapshots,last);
  check(timeline.length && listings.length && saved.at(-1)===last && t.tools===catalogue[listings.at(-1)].tools);
  check(['code','files','tests','markup','styles','source','commits','bot','merges','tools','blank','comment'].every(k=>count(t[k])));
  check(t.source+t.tests+t.markup+t.styles===t.code && saved.every(d=>{
    const s=snapshots[d];
    return count(s.code) && count(s.measured) && s.measured===s.expected && s.measured>0;
  }) && snapshots[last].code===t.code);
  check(timeline.every(d=>{
    const r=calendar[d];
    return [r.commits,r.merges,r.bot,r.active].every(count) && r.bot<=r.commits && r.merges<=r.commits &&
      r.active<=Math.min(t.measured,r.commits);
  }) && ['commits','bot','merges'].every(k=>sum(timeline.map(d=>calendar[d][k]))===t[k]));
  check(languages && Object.values(languages).every(count) && sum(Object.values(languages))===t.code);
  const langs=Object.entries(languages).map(([label,value])=>row(label,value)).sort(bySize);
  const parts=[row('Application & scripts',t.source),row('Tests',t.tests),row('Markup',t.markup),row('Styles',t.styles)].sort(bySize);
  const coverage=number(t.measured)+' of '+number(t.expected)+' repositories';
  const notices=[];
  if(now-Date.parse(observed)>48*3600000)notices.push('Latest complete reading is over two days old. Check the private collection run.');
  if(data.siteCounters){
    const {missing,observed:times}=data.siteCounters;
    const names={facts:'Facts',feed:'Feed cards',pageviews:'Lifetime views'};
    check(Array.isArray(missing) && times && missing.every(k=>Object.hasOwn(names,k)));
    for(const key of missing){
      const at=times[key];
      check(at===undefined || (typeof at==='string' && at.slice(0,10)===last && Date.parse(at)<=Date.parse(observed)));
      notices.push(names[key]+(at?' last read at '+at.slice(11,16)+' UTC. The latest attempt failed.':' unavailable for this reading.'));
    }
  }
  return {days,period:'Measured '+last+' · '+observed.slice(11,16)+' UTC · '+coverage,
    notice:notices.join(' '),
    metrics:[[t.code,'lines of code'],[t.commits,'commits in history'],[t.files,'source files']],
    source:'Daily scan scheduled for 06:26 UTC. Refresh reads the last saved report. Tool counts follow the last catalogue revision each day, carrying unchanged values forward. Commits use UTC committer dates across the current public catalogue repositories, once per repository, including merges and earlier work. Changing that set can change historical totals. The bot marker catches only some automation. cloc counts nonblank, non-comment lines by tracked path. Filters skip known data, generated files, vendor code, bundles and files over 2 MiB. Copies and unmarked generated files may remain. A test file counts as a test first. Only complete scans add snapshots.',
    charts:[growth(catalogue,listings,last),...activity(calendar,timeline[0],last,days),
      {id:'parts',tab:'Code mix',type:'rank',title:'What goes into the line count?',rows:parts,unit:'lines',
       insight:number(t.tests)+' lines of tests'+(t.code?' ('+number(t.tests*100/t.code)+'% of the total)':'')+
         '. The count leaves out '+number(t.comment)+' comment lines and '+number(t.blank)+' blank lines.'},
      {id:'line-languages',tab:'Languages',type:'rank',title:'Which languages make up the code?',rows:langs,unit:'lines',
       insight:number(langs.length)+' languages across '+number(t.files)+' files. Each file is counted under one language, including markup and styles.'},
      readings(snapshots,saved)]};
}
