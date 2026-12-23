// One next cron occurrence per workflow, as seen by the saved observer.
// Never project further runs, infer delivery or assume a watchdog ran.
const labels = {recent:'Recent', stale:'Overdue', unavailable:'Unavailable', invalid:'Invalid date', not_configured:'Workflow only'};
const countsAs = status => status==='invalid' ? 'unavailable' : status;
const hourLabel = hour => String(hour).padStart(2,'0');

export function scheduleSnapshot(report) {
  const checked = Date.parse(report.checked_at);
  const rows = report.rows.map(row => {
    const next = row.execution.next_schedule;
    const ms = typeof next==='string' && /(?:Z|[+-]\d\d:\d\d)$/.test(next) ? Date.parse(next) : NaN;
    const stamp = ms > checked ? new Date(ms).toISOString() : '';
    return {row, day:stamp.slice(0,10), hour:stamp ? Number(stamp.slice(11,13)) : null,
      time:stamp.slice(11,16), group:countsAs(row.output.status)};
  });
  rows.sort((a,b) => Number(!a.day)-Number(!b.day) || a.day.localeCompare(b.day) || a.time.localeCompare(b.time));
  const days = [...new Set(rows.map(item => item.day).filter(Boolean))];
  return {rows, days};
}

export function scheduleHours(rows, day='', group='') {
  const matches = rows.filter(item => (!day || item.day===day) && (!group || item.group===group));
  const hours = Array(24).fill(0);
  let unknown = 0;
  for (const item of matches) {
    if (item.hour===null) unknown++;
    else hours[item.hour]++;
  }
  return {matches, hours, unknown, peak:Math.max(...hours)};
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text!==undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function renderScheduleInsights(root, report) {
  const {rows, days} = scheduleSnapshot(report);
  if (!days.length) { root.replaceChildren(); return; }
  const box = element('details', undefined, 'schedule-insights');
  box.open = Boolean(root.firstElementChild?.open);
  const count = group => rows.filter(item => item.group===group).length;
  const tracked = rows.length-count('not_configured');
  const summary = element('summary','Refresh calendar · '+(tracked ? count('recent')+' of '+tracked+' published checks recent · '+count('stale')+' overdue · '+count('unavailable')+' unavailable or invalid' : 'Workflow-only checks'));
  const note = element('p','Hours group each workflow’s next scheduled time across the selected dates. These times come from the saved report and do not confirm runs or watchdog activity. Each published check has its own freshness limit.');
  const controls = element('div',undefined,'schedule-controls');
  function selector(title, choices) {
    const label = element('label',title+' '), select = element('select');
    for (const [key,name] of choices) select.add(new Option(name,key));
    label.append(select);
    controls.append(label);
    select.addEventListener('change',draw);
    return select;
  }
  const date = selector('Next date (UTC)',[['','All dates'],...days.map(day=>[day,day])]);
  const status = selector('Published check',[['','All checks'],['stale','Overdue'],['unavailable','Unavailable or invalid'],['recent','Recent'],['not_configured','Workflow only']]);
  const headline = element('p', undefined, 'schedule-headline');
  const chart = element('div',undefined,'schedule-hours');
  chart.setAttribute('role','group');
  chart.setAttribute('aria-label','Workflows by scheduled hour in UTC. Select an hour to filter, then select again to clear.');
  const results = element('p');
  results.setAttribute('aria-live','polite');
  const list = element('ul',undefined,'schedule-list');
  list.setAttribute('aria-label','Scheduled workflows');
  list.tabIndex = 0;
  box.append(summary,note,controls,headline,chart,results,list);
  root.replaceChildren(box);

  function draw() {
    const {matches,hours,unknown,peak} = scheduleHours(rows,date.value,status.value);
    const busiest = hours.flatMap((n,h) => n===peak ? [hourLabel(h)+':00'] : []);
    headline.textContent = peak ? 'Peak '+(busiest.length===1?'hour':'hours')+' · '+busiest.join(', ')+' UTC · '+peak+' workflow'+(peak===1?'':'s')+(busiest.length>1?' each':'') : 'No scheduled times in this selection.';
    chart.replaceChildren();
    chart.hidden = !peak;
    let selected = null;
    function show(hour) {
      selected = selected===hour ? null : hour;
      Array.from(chart.children).forEach((bar,i)=>bar.setAttribute('aria-pressed',String(i===selected)));
      const shown = selected===null ? matches : matches.filter(item=>item.hour===selected);
      results.textContent = shown.length+' workflow'+(shown.length===1?'':'s')+
        (selected===null ? (unknown ? ' · '+unknown+' without a future time' : '')+(peak?' · Select an hour to narrow the list.':'') :
          ' · '+hourLabel(selected)+':00–'+hourLabel(selected)+':59 UTC · Select again to clear.');
      list.replaceChildren();
      list.hidden = !shown.length;
      for (const {row,day,time} of shown) {
        const item = element('li');
        const name = element('a', (row.titles.join(', ') || row.repo)+' · '+row.workflow);
        name.href = 'https://github.com/'+row.repo+'/actions/workflows/'+row.workflow;
        name.target = '_blank';
        name.rel = 'noopener noreferrer';
        const badge = element('strong',labels[row.output.status]);
        badge.className = 'schedule-'+countsAs(row.output.status);
        item.append(element('span',day ? day+' '+time+' UTC' : 'No future time'),name,badge);
        list.append(item);
      }
    }
    hours.forEach((value,hour) => {
      const bar = element('button');
      bar.type = 'button';
      bar.disabled = !value;
      bar.title = hourLabel(hour)+':00–'+hourLabel(hour)+':59 UTC · '+value+' workflow'+(value===1?'':'s');
      bar.setAttribute('aria-label',bar.title);
      const fill = element('span');
      fill.style.height = (peak ? 100*value/peak : 0)+'%';
      bar.append(element('b',value || ''),fill,element('small',hourLabel(hour)));
      bar.addEventListener('click',()=>show(hour));
      chart.append(bar);
    });
    show(null);
  }
  box.addEventListener('toggle',()=>{if(box.open && !chart.children.length) draw();});
  if (box.open) draw();
}
