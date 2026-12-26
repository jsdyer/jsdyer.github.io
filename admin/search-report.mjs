// Google Search Console's Performance export has a separate CSV for each dimension.
function csvRows(input) {
  const text = input.replace(/^\uFEFF/, "");
  const firstLine = text.split(/\r?\n/, 1)[0];
  const delimiter = firstLine.includes(";") && !firstLine.includes(",") ? ";" : ",";
  const rows = [];
  let row = [], value = "", quoted = false, afterQuote = false;
  function finishRow() {
    row.push(value);
    if (row.some(cell => cell.trim() !== "")) rows.push(row);
    row = [];
    value = "";
  }
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (quoted) {
      if (char !== '"') value += char;
      else if (text[i + 1] === '"') { value += '"'; i++; }
      else { quoted = false; afterQuote = true; }
    } else if (char === delimiter) {
      row.push(value);
      value = "";
      afterQuote = false;
    } else if (char === "\r" || char === "\n") {
      if (char === "\r" && text[i + 1] === "\n") i++;
      finishRow();
      afterQuote = false;
    } else if (char === '"' && !value && !afterQuote) {
      quoted = true;
    } else if (afterQuote && /[ \t]/.test(char)) {
      continue;
    } else if (afterQuote || char === '"') {
      throw new Error("The CSV has a misplaced quotation mark. Export the report again.");
    } else {
      value += char;
    }
  }
  if (quoted) throw new Error("The CSV ends inside a quoted field. Export the complete report.");
  finishRow();
  return { rows, delimiter };
}

function count(value) {
  const number = value?.trim().replace(/[ \u00A0\u202F]/g, "") || "";
  if (!/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(number)) return null;
  const parsed = Number(number.replaceAll(",", ""));
  return Number.isSafeInteger(parsed) ? parsed : null;
}

function positivePosition(value, delimiter) {
  const text = value?.trim() || "";
  const position = Number(delimiter === ";" ? text.replace(",", ".") : text);
  return Number.isFinite(position) && position > 0 ? position : null;
}

export function readQueryReport(input) {
  const { rows, delimiter } = csvRows(input);
  const header = (rows.shift() || []).map(cell => cell.trim().toLowerCase());
  const column = (...names) => header.findIndex(label => names.includes(label));
  const query = column("top queries", "query", "queries", "requêtes", "requêtes les plus fréquentes", "principales requêtes", "requêtes les plus populaires");
  const clicks = column("clicks", "clics"), impressions = column("impressions");
  const position = column("position", "average position", "position moyenne");
  if (query < 0 || clicks < 0 || impressions < 0) {
    throw new Error("Choose Queries.csv from the Search Console Performance export. It must include search phrases, clicks and impressions.");
  }
  const queries = [];
  let invalid = 0;
  for (const row of rows) {
    const phrase = row[query]?.trim(), c = count(row[clicks]), n = count(row[impressions]);
    if (!phrase || c === null || n === null) { invalid++; continue; }
    queries.push({ phrase, clicks: c, impressions: n, ctr: n ? c / n : null,
      position: positivePosition(row[position], delimiter) });
  }
  return { queries, invalid };
}

export function readSearchReport(input, catalog) {
  const { rows, delimiter } = csvRows(input);
  const header = (rows.shift() || []).map(cell => cell.trim().toLowerCase());
  const col = (...names) => header.findIndex(label => names.includes(label));
  const page = col("top pages", "pages", "page", "url", "pages les plus populaires", "pages principales");
  const clicks = col("clicks", "clics");
  const impressions = col("impressions");
  const position = col("position", "average position", "position moyenne");
  if (page < 0 || clicks < 0 || impressions < 0)
    throw new Error("Choose Pages.csv from a Search Console Performance export. It must include page URLs, clicks and impressions.");

  const titles = new Map(catalog.filter(t => t.access === "browser").map(t => [t.id, t.title]));
  const nested = new Map(catalog.filter(t=>t.parent && titles.has(t.parent)).map(t=>[t.parent+'/'+t.id,t.id]));
  const groups = new Map();
  let unmatched = 0, invalid = 0;
  for (const row of rows) {
    let url;
    try { url = new URL(row[page]); } catch { invalid++; continue; }
    const [,parent,child] = url.pathname.split("/");
    const slug = nested.get(parent+'/'+child) || parent;
    if (!["http:", "https:"].includes(url.protocol) || !["coolcode.ca", "www.coolcode.ca"].includes(url.hostname)
        || url.port || url.username || url.password || !titles.has(slug)) { unmatched++; continue; }
    const c = count(row[clicks]), n = count(row[impressions]);
    if (c === null || n === null) { invalid++; continue; }
    const group = groups.get(slug) || { id: slug, title: titles.get(slug), clicks: 0, impressions: 0, weighted: 0, positioned: 0 };
    group.clicks += c;
    group.impressions += n;
    const p = positivePosition(row[position], delimiter);
    if (p !== null) {
      group.positioned += n;
      group.weighted += n * p;
    }
    groups.set(slug, group);
  }
  const tools = [...groups.values()].map(g => ({
    id: g.id, title: g.title, clicks: g.clicks, impressions: g.impressions,
    ctr: g.impressions ? g.clicks / g.impressions : null,
    position: g.positioned && g.positioned === g.impressions ? g.weighted / g.positioned : null,
  })).sort((a, b) => b.clicks - a.clicks || b.impressions - a.impressions || a.title.localeCompare(b.title));
  return { tools, unmatched, invalid };
}

// Daily Search Console exports use Pacific dates. UTC arithmetic below operates
// on date labels so a daylight saving transition still covers seven dates.
const pacific = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "America/Los_Angeles", year: "numeric", month: "2-digit", day: "2-digit",
});

function week(days) {
  let clicks = 0, impressions = 0, weighted = 0;
  for (const row of days) {
    clicks += row.clicks;
    impressions += row.impressions;
    weighted += row.impressions * row.position;
  }
  if (!Number.isSafeInteger(clicks) || !Number.isSafeInteger(impressions) || !Number.isFinite(weighted))
    throw new Error("Check the size of the values in Chart.csv.");
  return {
    from: days[0].date, through: days[6].date, clicks, impressions,
    ctr: impressions ? clicks / impressions : null,
    position: impressions ? weighted / impressions : null,
  };
}

export function readChartReport(input, now = new Date()) {
  const {rows, delimiter} = csvRows(input);
  const header = (rows.shift() || []).map(cell => cell.trim().toLowerCase());
  const index = (...names) => {
    const matches = header.flatMap((label, i) => names.includes(label) ? [i] : []);
    if (matches.length !== 1)
      throw new Error("Choose daily Chart.csv with Date, Clicks, Impressions and Position from Search Console.");
    return matches[0];
  };
  const date = index("date"), clicks = index("clicks", "clics"), impressions = index("impressions");
  const position = index("position", "average position", "position moyenne");
  const today = pacific.format(now), dates = new Set(), days = [];
  for (const row of rows) {
    const day = row[date]?.trim();
    const time = Date.parse(day + "T00:00:00Z");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !Number.isFinite(time)
        || new Date(time).toISOString().slice(0, 10) !== day || day > today)
      throw new Error("Choose daily rows with dates in YYYY-MM-DD format through today in Pacific time.");
    if (dates.has(day)) throw new Error("Chart.csv has repeated dates. Use one daily total per date.");
    dates.add(day);
    if (day === today) continue;
    const c = count(row[clicks]), n = count(row[impressions]);
    const raw = row[position]?.trim() || "";
    const value = delimiter === ";" ? raw.replace(",", ".") : raw;
    const p = /^\d+(?:\.\d+)?$/.test(value) ? Number(value) : NaN;
    if (row.length !== header.length || c === null || n === null ||
        (n ? !Number.isFinite(p) || p < 1 : c !== 0 || (p !== 0 && !["", "-", "—"].includes(raw))))
      throw new Error("Check the clicks, impressions and average position in Chart.csv for " + day + ".");
    days.push({date: day, time, clicks: c, impressions: n, position: n ? p : 0});
  }
  const latest = days.sort((a, b) => a.time - b.time).slice(-14);
  if (latest.length !== 14 || latest[13].time - latest[0].time !== 13 * 86400000)
    throw new Error("Export at least 14 consecutive daily rows before today in Pacific time. The most recent 14 must have no gaps.");
  return {before: week(latest.slice(0, 7)), after: week(latest.slice(7)), excludedToday: dates.has(today)};
}

export function explainChart({before, after}) {
  const delta = after.clicks - before.clicks;
  const count = Math.abs(delta).toLocaleString("en-CA");
  const change = delta ? count + (delta < 0 ? " fewer" : " more") + (Math.abs(delta) === 1 ? " click" : " clicks")
    : "the same number of clicks";
  const comparable = before.impressions && after.impressions;
  const better = comparable && after.position < before.position;
  const intro = better && delta < 0 ? "Average position improved, but the later week had " + change + ". "
    : "The later week had " + change + ". ";
  if (!comparable) return intro + "A week with zero impressions has no measurable click-through rate or position.";
  const volume = Math.sign(after.impressions - before.impressions);
  const rate = Math.sign(after.ctr - before.ctr);
  if (delta < 0) {
    if (volume < 0 && rate < 0) return intro + "Both impressions and click-through rate fell.";
    if (volume < 0) return intro + (rate > 0 ? "Fewer impressions outweighed the higher click-through rate."
      : "Impressions fell while click-through rate held steady.");
    return intro + (volume > 0 ? "The lower click-through rate outweighed the increase in impressions."
      : "Click-through rate fell on the same number of impressions.");
  }
  const direction = sign => sign > 0 ? "rose" : sign < 0 ? "fell" : "held steady";
  return intro + "Impressions " + direction(volume) + " and click-through rate " + direction(rate) + ".";
}
