// Read the same anonymous totals on the homepage and in Admin. Never attach
// the private session or a page address to this public request.
function validDay(day) {
  return typeof day === "string" && /^\d{4}-\d\d-\d\d$/.test(day)
    && Number.isFinite(Date.parse(day)) && new Date(day).toISOString().slice(0,10) === day;
}
function series(row) {
  if (!Number.isSafeInteger(row?.views) || row.views < 0 || !validDay(row.first) ||
      !validDay(row.last) || row.first > row.last) return null;
  return {first:row.first, last:row.last, views:row.views};
}
function within(row, parent) {
  return row && row.views <= parent.views && row.first >= parent.first && row.last <= parent.last ? row : null;
}
// Earlier versions of /total returned eligible opens in the same field.
// Only a dated review can supply the homepage number.
export function validReviewTime(stamp) {
  return typeof stamp === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:00\.000Z$/.test(stamp)
    && Number.isFinite(Date.parse(stamp)) && new Date(stamp).toISOString() === stamp;
}
export async function publicCount() {
  const get = url => fetch(url, {
    credentials: "omit", referrerPolicy: "no-referrer", redirect: "error",
    signal: AbortSignal.timeout(5000),
  });
  const primary = await get("https://intake.coolcode.ca/total").catch(() => null);
  // One read of the last published snapshot during an origin outage.
  // Preserve the original review time and never replace a rejected request.
  const backup = !primary || primary.status === 408 || primary.status >= 500;
  const response = backup ? await get("https://coolcode-preview-counter.jeffdyer.workers.dev/total") : primary;
  if (!response.ok) throw Error("Counter unavailable");
  const data = await response.json(), row = series(data);
  if (!row) throw Error("Invalid counter");
  const filtered = within(series(data.filtered),row);
  const candidate = within(series(data.opens),filtered || row);
  const checked = data.opens?.checked;
  const opens = candidate && validReviewTime(checked) && checked.slice(0,10) >= candidate.last
    ? {...candidate,checked} : null;
  return {...row, filtered, opens, backup, readAt: new Date().toISOString()};
}
