// Read exactly the same anonymous aggregate on the homepage and in admin.
// Never attach the private session or a page address to this public request.
export async function publicCount() {
  const response = await fetch("https://coolcode-preview-counter.jeffdyer.workers.dev/total", {
    credentials: "omit", referrerPolicy: "no-referrer", redirect: "error",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw Error("Counter unavailable");
  const {first, last, views} = await response.json();
  const validDay = day => typeof day === "string" && /^\d{4}-\d\d-\d\d$/.test(day)
    && Number.isFinite(Date.parse(day)) && new Date(day).toISOString().slice(0,10) === day;
  if (!Number.isSafeInteger(views) || views < 0 || !validDay(first) || !validDay(last) || first > last)
    throw Error("Invalid counter");
  return {first, last, views, readAt: new Date().toISOString()};
}
