// One selection for the signed-in tab. No visitor data or owner preferences
// are written to browser storage. A failed filtered request must stay failed.
export const filters = new Map([
  ['opens', 'Filtered opens'],
  ['clear', 'Exclude detected automation'],
  ['all', 'All recorded views'],
  ['automation', 'Automation only'],
  ['reloads', 'Refreshes only']
]);
export const modeOf = metrics => metrics?.screening ? metrics.screening.mode || 'clear' : 'all';
export const filterLabel = mode => mode === 'clear' ? 'Detected automation excluded' : filters.get(mode);
export const isBreakdown = mode => mode==='automation' || mode==='reloads';
export const filterHelp = new Map([
  ['opens','Excludes detected automation, refreshes and unknown navigation types. Back and forward visits can count. Some bots may get through.'],
  ['clear','Excludes detected automation. Includes refreshes and loads with no known navigation type. Some bots may get through.'],
  ['all','Includes refreshes, detected bots and older loads from before screening began.'],
  ['automation','Only browser reports flagged as automated, including flagged refreshes and reports with unknown navigation. Use HTTP requests for crawlers that never run JavaScript.'],
  ['reloads','Only browser reports marked as reloads that passed automation screening. Compare reloads with new opens to spot repeated checks, retry loops and auto-refreshing tabs. Returning by link or Back is a separate navigation.']
]);

export function trafficSelection(initial) {
  const offered = initial?.availableFilters;
  // Older Workers do not have counts for the two breakdowns. Never offer
  // one by subtracting unrelated series, especially before screening began.
  const choices = new Map([...filters].filter(([key])=>!isBreakdown(key) ||
    Array.isArray(offered) && offered.includes(key)));
  let mode = Array.isArray(offered) && offered.includes('opens') && Date.parse(initial.interactionsBegan) > 0
    ? 'opens' : Array.isArray(offered) && offered.includes('clear') ? 'clear' : modeOf(initial);
  const change = new EventTarget();
  return (select, signal, refresh) => {
    select.replaceChildren(...Array.from(choices, ([key, label]) => new Option(label, key)));
    select.value = mode;
    change.addEventListener('change', () => {
      select.value = mode;
      refresh();
    }, {signal});
    select.addEventListener('change', () => {
      if (select.value === mode || !choices.has(select.value)) return;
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
  if (mode==='reloads' && f.reloads!==undefined && f.reloads!==f.included) return false;
  const agrees = rows => Array.isArray(rows) && rows.every(r=>valid(r?.views)) &&
    rows.reduce((n,row)=>n+row.views,0) === f.included;
  return agrees(data.tools) && agrees(data.hours ? data.intervals ?? data.hourly : data.daily);
}
