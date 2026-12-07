import {catalogueLink} from './tool-link.mjs';
import {privateRequest} from './stats.mjs';

const el = id => document.getElementById(id);
const number = value => value.toLocaleString('en-CA');
const validTime = value => typeof value === 'string' && Number.isFinite(Date.parse(value));
const time = value => new Date(value).toISOString().slice(0,16).replace('T',' ') + ' UTC';
const later = row => row.last_ok_at !== null && Date.parse(row.last_ok_at) > Date.parse(row.last_at);

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

export function validateErrors(data, days) {
  if (!data || data.days !== days || !validTime(data.generated_at) || typeof data.truncated !== 'boolean' ||
      !Array.isArray(data.rows) || data.rows.some(row => !row ||
        typeof row.route !== 'string' || !row.route || /[?#]/.test(row.route) ||
        typeof row.code !== 'string' || !row.code ||
        !Number.isInteger(row.status) || !(row.status === 429 || (row.status >= 500 && row.status < 600) ||
          ([401,403].includes(row.status) && row.code === "loc_http_" + row.status)) ||
        !Number.isSafeInteger(row.count) || row.count < 1 || !validTime(row.first_at) || !validTime(row.last_at) ||
        Date.parse(row.first_at) > Date.parse(row.last_at) || (row.last_ok_at !== null && !validTime(row.last_ok_at)))) {
    throw Error('The Worker returned an unexpected error report. Refresh to try again.');
  }
  if (data.tests !== undefined && (!Array.isArray(data.tests) || data.tests.some(row =>
      !row || !['worker','local'].includes(row.origin) || row.route !== '/api/inspectiontrail/search' ||
      row.status !== 502 || row.code !== 'inspection_source_changed' || !validTime(row.tested_at) ||
      (row.recovered_at !== null && !validTime(row.recovered_at))))) throw Error('Invalid test history');
  return data;
}

function failure(row, title) {
  const card = node('article', undefined, 'error-row');
  const description = node('div');
  const heading=node('h4');
  heading.append(title);
  description.append(heading, node('code', row.route),
    node('p', 'HTTP ' + row.status + ' · ' + number(row.count) + (row.count === 1 ? ' failure' : ' failures')),
    node('code', row.code));
  const dates = node('dl');
  for (const [label, date] of [['First failure',row.first_at], ['Latest failure',row.last_at],
                               ['Latest success on this route',row.last_ok_at]]) {
    dates.append(node('dt', label), node('dd', date ? time(date) : 'None recorded in this period'));
  }
  const state = node('div');
  const sameMinute = row.last_ok_at && Date.parse(row.last_ok_at) === Date.parse(row.last_at);
  state.append(later(row) ? node('strong','Later success recorded','later') :
    node('strong',sameMinute ? 'Success in the same minute. Order unknown.' : 'No later success recorded'));
  state.append(node('p', row.code === 'refresh_in_progress' ?
    'Another request was refreshing this area. Plane Here retries once. Check persistent waits if the same lookup still fails.' :
    row.status === 429 ? 'Check the shared quota and retry window.' :
    [401,403].includes(row.status) ? 'The newspaper source denied this request. Check its availability and access terms.' :
    row.status === 504 ? 'Check how long the source takes to respond.' :
    row.status === 502 ? 'Try the source directly. Check its response format and the CoolCode parser.' :
    'Repeat the lookup and check the Worker and its data source.'));
  card.append(description,dates,state);
  return card;
}

function testHistory(rows) {
  const box=el('errors-tests');
  const heading=node('h4','Recorded tests · '+number(rows.length));
  const note=node('p','Tests stay here across all time ranges. They are excluded from visitor incident totals.');
  const item=row=>{
    const local=row.origin==='local';
    const card=node('article',undefined,'error-row');
    const what=node('div');
    what.append(node('strong','Inspection Trail · HTTP 502 · Test'),node('p',local?'Imported local replay':'Deployed Worker test'),
      node('code',row.route),node('p',row.code));
    const when=node('div');
    when.append(node('p',time(row.tested_at)));
    if(row.recovered_at) when.append(node('p','Replay succeeded at '+time(row.recovered_at)));
    card.append(what,when,node('p',local?'The previous parser rejected shared report IDs. The corrected parser accepted the same listings.':
      'The live Worker rejected a deliberately incomplete sample as expected. Public searches continued normally.'));
    return card;
  };
  box.replaceChildren(heading,note,...rows.slice(0,2).map(item));
  if(rows.length>2) {
    const older=node('details');
    older.append(node('summary','Earlier tests ('+number(rows.length-2)+')'),...rows.slice(2).map(item));
    box.append(older);
  }
}

export function initializeErrors(session, catalog, samples, notify=()=>{}, refreshNames=()=>{}) {
  const panel = el('errors-panel'), days = el('errors-days'), button = el('errors-refresh');
  const status = el('errors-status'), filters = el('errors-filters'), find = el('errors-find');
  const show = el('errors-show'), count = el('errors-count'), list = el('errors-list');
  const entry = row => row.route==='/api/newspapers/search' ? null : catalog.find(t=>t.access==='browser' && t.id===row.route.split('/')[2]);
  const title = row => row.route==='/api/newspapers/search' ? 'Headline Vault and Old News Oddities' : entry(row)?.title || 'Worker route';
  const tests=el('errors-tests');
  const controls=node('details'), run=node('button','Run and record a 502 test'), result=node('p');
  result.setAttribute('role','status');
  run.type='button';
  controls.append(node('summary','Test Inspection Trail error logging'),node('p',
    'The Worker will read a deliberately incomplete listing and keep the resulting 502 in the test history. This does not change the public search.'),run,result);
  tests.after(controls);
  run.addEventListener('click',async()=>{
    run.disabled=true;
    result.textContent='Running the test…';
    try {
      const receipt=await privateRequest('/admin/errors',session,{method:'POST'});
      if(receipt.recorded!==true || receipt.status!==502 || receipt.code!=='inspection_source_changed') throw Error();
      result.textContent='Recorded the expected HTTP 502. See the test history above.';
      await load();
    } catch(error) {
      if(error.status===401 || error.status===403) return session.lock();
      result.textContent='Could not confirm the test. Refresh the history before trying again.';
    } finally { run.disabled=false; }
  });
  let rows = [], started = false;
  function render() {
    const query = find.value.trim().toLowerCase();
    const matches = rows.filter(row =>
      (show.value !== 'open' || !later(row)) && (show.value !== 'limited' || row.status === 429) &&
      [title(row),row.route,row.status,row.code].join(' ').toLowerCase().includes(query));
    count.textContent = matches.length ? 'Showing ' + number(matches.length) + ' of ' + number(rows.length) +
      (rows.length === 1 ? ' group' : ' groups') + ', latest failure first.' : 'No groups match these filters.';
    list.replaceChildren(...matches.map(row => failure(row,catalogueLink(entry(row),title(row)))));
  }
  async function load() {
    if (button.disabled || session.signal.aborted) return;
    started = true;
    button.disabled = days.disabled = true;
    status.textContent = 'Loading the private error log…';
    rows = [];
    filters.hidden = true;
    count.textContent = '';
    list.replaceChildren();
    try {
      const [payload] = await Promise.all([privateRequest('/admin/errors?days=' + days.value,session),refreshNames()]);
      const data = validateErrors(payload, Number(days.value));
      if (session.signal.aborted) return;
      rows = data.rows;
      testHistory(data.tests || []);
      notify(data);
      const total = rows.reduce((sum,row) => sum + row.count,0);
      const summary = total ? (data.truncated ? 'At least ' : '') + number(total) +
        (total === 1 ? ' recorded failure.' : ' recorded failures.') :
        'No failures recorded in this period. Quiet or unmonitored routes may have no entries.';
      status.textContent = (data.tests?.length && !rows.length ?
        'No non-test Worker failures in this period. '+number(data.tests.length)+' recorded test'+(data.tests.length===1?'':'s')+' below.' : summary) + ' Checked ' + time(data.generated_at) + '.' +
        (data.truncated ? ' Only the latest groups are shown. Choose a shorter period for more detail.' : '');
      if (rows.length) {
        filters.hidden = false;
        render();
      }
    } catch (error) {
      if (session.signal.aborted) return;
      if (error.status === 401 || error.status === 403) return session.lock();
      notify(null);
      tests.replaceChildren(node('p','Test history unavailable. Refresh to try again.'));
      status.textContent = 'Error log unavailable. The number of failures is unknown. Try refreshing.';
    } finally {
      if (!session.signal.aborted) button.disabled = days.disabled = false;
    }
  }
  find.addEventListener('input', render);
  show.addEventListener('change', render);
  button.addEventListener('click', () => { samples(true); load(); });
  days.addEventListener('change', load);
  panel.addEventListener('toggle', () => {
    if (!panel.open) return;
    samples();
    if (!started) load();
  });
  document.querySelectorAll('a[href="#errors"]').forEach(link => link.addEventListener('click', () => { panel.open = true; }));
  if (location.hash === '#errors') panel.open = true;
  return load;
}
