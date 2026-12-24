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
export async function publicCount() {
  const response = await fetch("https://coolcode-preview-counter.jeffdyer.workers.dev/total", {
    credentials: "omit", referrerPolicy: "no-referrer", redirect: "error",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw Error("Counter unavailable");
  const data = await response.json(), row = series(data);
  if (!row) throw Error("Invalid counter");
  const filtered = series(data.filtered);
  const valid = filtered && filtered.views <= row.views &&
    filtered.first >= row.first && filtered.last <= row.last;
  return {...row, filtered:valid ? filtered : null, readAt: new Date().toISOString()};
}
