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
  return data;
}

function failure(row, title) {
  const card = node('article', undefined, 'error-row');
  const description = node('div');
  description.append(node('h4', title), node('code', row.route),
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
  state.append(node('p', row.status === 429 ? 'Check the shared quota and retry window.' :
    [401,403].includes(row.status) ? 'The newspaper source denied this request. Check its availability and access terms.' :
    row.status === 504 ? 'Check how long the source takes to respond.' :
    row.status === 502 ? 'Try the source directly. Check its response format and the CoolCode parser.' :
    'Repeat the lookup and check the Worker and its data source.'));
  card.append(description,dates,state);
  return card;
}

export function initializeErrors(session, catalog, samples) {
  const panel = el('errors-panel'), days = el('errors-days'), button = el('errors-refresh');
  const status = el('errors-status'), filters = el('errors-filters'), find = el('errors-find');
  const show = el('errors-show'), count = el('errors-count'), list = el('errors-list');
  const titles = new Map(catalog.map(tool => [tool.id,tool.title]));
  const title = row => titles.get(row.route.split('/')[2]) || 'Worker route';
  let rows = [], started = false;
  function render() {
    const query = find.value.trim().toLowerCase();
    const matches = rows.filter(row =>
      (show.value !== 'open' || !later(row)) && (show.value !== 'limited' || row.status === 429) &&
      [title(row),row.route,row.status,row.code].join(' ').toLowerCase().includes(query));
    count.textContent = matches.length ? 'Showing ' + number(matches.length) + ' of ' + number(rows.length) +
      (rows.length === 1 ? ' group' : ' groups') + ', latest failure first.' : 'No groups match these filters.';
    list.replaceChildren(...matches.map(row => failure(row,title(row))));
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
      const data = validateErrors(await privateRequest('/admin/errors?days=' + days.value,session), Number(days.value));
      if (session.signal.aborted) return;
      rows = data.rows;
      const total = rows.reduce((sum,row) => sum + row.count,0);
      const summary = total ? (data.truncated ? 'At least ' : '') + number(total) +
        (total === 1 ? ' recorded failure.' : ' recorded failures.') :
        'No failures recorded in this period. Quiet or unmonitored routes may have no entries.';
      status.textContent = summary + ' Checked ' + time(data.generated_at) + '.' +
        (data.truncated ? ' Only the latest groups are shown. Choose a shorter period for more detail.' : '');
      if (rows.length) {
        filters.hidden = false;
        render();
      }
    } catch (error) {
      if (session.signal.aborted) return;
      if (error.status === 401 || error.status === 403) return session.lock();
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
}
