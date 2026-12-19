// Card inventory only. Counts come from the same in-memory rows as the scroll.
import { labels } from "./mix.mjs";

const fields = {
  type: ["Kind of card", r => labels[r.kind]],
  subject: ["Subject", r => r.kind === "science" ? r.topic.split(" · ")[0] : r.topic],
  access: ["Access", r => r.install ? "Install" : "Browser"],
  publisher: ["Publisher", r => r.publisher],
  website: ["Source website", r => {
    try { return new URL(r.source).hostname.replace(/^www\./, ""); }
    catch { return ""; }
  }],
  collection: ["Collection", r => r.group?.name],
  interval: ["Time scale", r => ({
    check: "Individual checks", day: "Daily", month: "Monthly", quarter: "Quarterly",
    year: "Annual", irregular: "Irregular", snapshot: "Snapshot",
  })[r.group?.rate] || r.group?.rate],
  selection: ["Chart selection", r => r.world ? "World Tour" : r.featured ? "Other hand-picked stories" : "Other charts"],
  evidence: ["Evidence label", r => r.topic.split(" · ").slice(1).join(" · ")],
  format: ["Visual format", r => r.label?.split(" · ")[0]],
  project: ["Project", r => r.label?.split(" · ").slice(1).join(" · ")],
  tool: ["Tool", r => r.action],
  month: ["Month", r => r.date?.slice(0, 7)],
  series: ["News series", r => r.series || "Other news"],
  media: ["Media", r => r.image ? "Image" : "Link to NASA"],
  credit: ["Credit", r => r.credit],
  origin: ["Source selection", r => r.publicSource ? "Included in Public sources only" : "Other cards"],
};
export const byKind = {
  all: ["type", "subject", "origin"],
  saved: ["type", "subject", "origin"],
  tools: ["subject", "access"],
  charts: ["subject", "publisher", "collection", "website", "interval", "selection", "origin"],
  visuals: ["subject", "format", "project"],
  science: ["subject", "evidence"],
  cabinet: ["subject"],
  facts: ["subject", "publisher", "tool", "website", "origin"],
  space: ["month", "media", "credit"],
  latest: ["subject", "publisher", "month", "website", "origin"],
  news: ["subject", "month", "series"],
};
export const fieldName = key => fields[key][0];
const value = (r, key) => fields[key][1](r) || "Unspecified";
export function selections(kind, params) {
  return Object.fromEntries(byKind[kind].filter(k => params.get(k)).map(k => [k, params.get(k)]));
}
export function narrow(rows, filters, except) {
  const pairs = Object.entries(filters).filter(([k]) => k !== except);
  return rows.filter(r => pairs.every(([key, v]) => value(r, key) === v));
}
export function breakdown(rows, filters, key) {
  const totals = new Map();
  for (const r of narrow(rows, filters, key)) {
    const v = value(r, key);
    totals.set(v, (totals.get(v) || 0) + 1);
  }
  return [...totals].sort(([a, x], [b, y]) => x === y ? a.localeCompare(b) : y - x);
}
