import {productViews} from './traffic-sections.mjs';
import {ownerFetch} from './session.mjs';
export function genreUsage(catalog, rows) {
  const {tools,values:views} = productViews(catalog,rows.map(row=>[row.tool,row.views]));
  const groups = new Map();
  for (const tool of tools) {
    if (tool.access !== 'browser') continue;
    const genre = tool.genre || 'Unclassified';
    if (!groups.has(genre)) groups.set(genre, {genre, total:0, active:0, size:0, peak:0, leaders:[]});
    const group = groups.get(genre);
    group.size++;
    const count = views.get(tool.id) || 0;
    if (!count) continue;
    group.active++;
    group.total += count;
    if (count > group.peak) {
      group.peak = count;
      group.leaders = [];
    }
    if (count === group.peak) group.leaders.push(tool.id);
  }
  return [...groups.values()].sort((a,b) => b.total - a.total || a.genre.localeCompare(b.genre));
}

export function repoFromSource(source) {
  const match = /^https:\/\/github\.com\/jsdyer\/([a-z0-9][a-z0-9.-]*)(?:\/.*)?$/i.exec(source || '');
  return match?.[1] || null;
}

// The traffic endpoints can return different sets of dates. Preserve explicit zeroes.
export function dailyTraffic(report, metric) {
  if (!Array.isArray(report?.[metric]) || report[metric].length > 15) return null;
  const series = new Map();
  for (const row of report[metric]) {
    const instant = new Date(row?.timestamp);
    if (typeof row?.timestamp !== 'string' || !Number.isFinite(instant.getTime())
        || row.timestamp !== instant.toISOString().slice(0,10) + 'T00:00:00Z'
        || ![row.count, row.uniques].every(n => Number.isSafeInteger(n) && n >= 0)
        || row.uniques > row.count) return null;
    const day = instant.toISOString().slice(0, 10);
    if (series.has(day)) return null;
    series.set(day, {count:row.count, uniques:row.uniques});
  }
  const peak = Math.max(0, ...[...series.values()].map(row => row.count));
  const peakDays = [...series].filter(([, row]) => peak > 0 && row.count === peak)
    .map(([day]) => day).sort();
  return {series, peak, peakDays};
}

// Join days rather than rows. A missing measure stays unknown even if the
// other endpoint returned a value. Never sum daily visitors across the window.
export function repositoryTrend(views, clones, today = new Date().toISOString().slice(0,10)) {
  const dates = [...(views?.series.keys() || []), ...(clones?.series.keys() || [])].sort();
  if (!dates.length) return null;
  const start = Date.parse(dates[0]), end = Date.parse(dates.at(-1));
  if (end - start > 14 * 86400000) return null;
  const points = [];
  for (let t = start; t <= end; t += 86400000) {
    const day = new Date(t).toISOString().slice(0,10);
    const partial = day === today;
    const values = [views, clones].flatMap(s => {
      const row = s?.series.get(day);
      return [row?.count ?? null, row?.uniques ?? null];
    });
    points.push({label:day + ' UTC' + (partial ? ' · so far' : ''), tick:day.slice(5), values, partial});
  }
  return {title:'Daily activity on GitHub', points,
    metrics:['Views','Unique visitors','Full clones','Unique cloners'],
    initial:!views?.series.size || (!views.peak && clones?.peak) ? 2 : 0,
    peakLabel:'Full-day peak',
    note:'Select a bar for the figures. A dash means no daily count was supplied. Stripes mark today, excluded from the peak.'};
}

export async function gitTraffic(repo, metric, session, signal) {
  if (typeof repo !== 'string' || !/^[a-z0-9][a-z0-9.-]{0,99}$/i.test(repo) || !['views','clones','referrers'].includes(metric)) {
    throw Error('Unsupported repository or traffic metric.');
  }
  const endpoint = metric === 'referrers' ? 'popular/referrers' : metric;
  const response = await ownerFetch(session,'/admin/saved/traffic/'+repo+'/'+metric,'https://api.github.com/repos/jsdyer/' + repo + '/traffic/' + endpoint, {
    headers:{Accept:'application/vnd.github+json',Authorization:'Bearer ' + session.token},
    signal:AbortSignal.any([signal, session.signal, AbortSignal.timeout(12000)]),
    cache:'no-store', credentials:'omit', redirect:'error', referrerPolicy:'no-referrer',
  });
  if (!response.ok) {
    if (response.status === 401) session.lock?.();
    if (response.status === 429 || response.headers.get('x-ratelimit-remaining') === '0')
      throw Error('GitHub rate limit reached. Retry later.');
    if ([403,404].includes(response.status))
      throw Error('Check that the token includes this repository and Administration read access.');
    throw Error('GitHub returned HTTP ' + response.status + '.');
  }
  const data = await response.json();
  if (metric === 'referrers') {
    const {repoReferrers} = await import('./repo-referrers.mjs');
    const sources = repoReferrers(data);
    if (!sources) throw Error('GitHub returned an unreadable list of referring sites.');
    return sources;
  }
  if (![data?.count, data?.uniques].every(n => Number.isSafeInteger(n) && n >= 0) || data.uniques > data.count)
    throw Error('GitHub returned an unreadable traffic count.');
  return data;
}
