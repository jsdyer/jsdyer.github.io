// One selection for the signed-in tab. No visitor data or owner preferences
// are written to browser storage. A failed filtered request must stay failed.
export const filters = new Map([
  ['opens', 'Filtered opens'],
  ['clear', 'Exclude detected automation'],
  ['all', 'All recorded views']
]);
export const modeOf = metrics => metrics?.screening ? metrics.screening.mode || 'clear' : 'all';
export const filterLabel = mode => mode === 'clear' ? 'Detected automation excluded' : filters.get(mode);

export function trafficSelection(initial) {
  const offered = initial?.availableFilters;
  let mode = Array.isArray(offered) && offered.includes('opens') && Date.parse(initial.interactionsBegan) > 0
    ? 'opens' : Array.isArray(offered) && offered.includes('clear') ? 'clear' : modeOf(initial);
  const change = new EventTarget();
  return (select, signal, refresh) => {
    select.replaceChildren(...Array.from(filters, ([key, label]) => new Option(label, key)));
    select.value = mode;
    change.addEventListener('change', () => {
      select.value = mode;
      refresh();
    }, {signal});
    select.addEventListener('change', () => {
      if (select.value === mode || !filters.has(select.value)) return;
      mode = select.value;
      change.dispatchEvent(new Event('change'));
    }, {signal});
  };
}

const valid = n => Number.isSafeInteger(n) && n >= 0;
export function matchesFilter(data, mode) {
  if (!filters.has(mode) || modeOf(data) !== mode) return false;
  const f = data.screening;
  if (!f) return mode === 'all';
  if (mode === 'all' || ![f.recorded,f.measured,f.included].every(valid) ||
      f.included !== data.totalViews || f.included > f.measured || f.measured > f.recorded) return false;
  if (mode==='opens' && (!valid(f.flagged) || !valid(f.reloads) || f.flagged+f.reloads+f.included!==f.measured)) return false;
  const agrees = rows => Array.isArray(rows) && rows.every(r=>valid(r?.views)) &&
    rows.reduce((n,row)=>n+row.views,0) === f.included;
  return agrees(data.tools) && agrees(data.hours ? data.intervals ?? data.hourly : data.daily);
}
