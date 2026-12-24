import {referralDomain} from '../metrics/referral-site.mjs';

// The same reducer runs on GitHub's response in a tab-only session and before
// the Worker replies to a saved session. Its output can safely be checked again.
export function repoReferrers(rows) {
  if (!Array.isArray(rows) || rows.length > 10) return null;
  const counts = new Map();
  for (const row of rows) {
    if (typeof row?.referrer !== 'string' || !Number.isSafeInteger(row.count) || row.count < 1) return null;
    // GitHub uses a service label for some search engines, and hosts elsewhere.
    const name = /^(Google|Bing|Yahoo|DuckDuckGo|Baidu|Yandex|GitHub)$/.test(row.referrer)
      ? row.referrer : referralDomain(row.referrer.toLowerCase());
    const total = (counts.get(name) || 0) + row.count;
    if (!Number.isSafeInteger(total)) return null;
    counts.set(name, total);
  }
  const sources = [];
  let other = 0;
  for (const [referrer, count] of counts) {
    if (referrer && count >= 3) sources.push({referrer, count});
    else other += count;
  }
  if (!Number.isSafeInteger(other)) return null;
  sources.sort((a,b) => b.count - a.count || a.referrer.localeCompare(b.referrer));
  if (other) sources.push({referrer:'', count:other});
  return sources;
}
