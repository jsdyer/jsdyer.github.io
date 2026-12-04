const DAY = 86400000;
const code = /^[CS]-\d+$/;
const session = /^\d+-\d+$/;
const iso = time => new Date(time).toISOString().slice(0, 10);
const dated = d => /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(Date.parse(d)) && iso(Date.parse(d)) === d;
export const elapsed = (start, end) => dated(start) && dated(end) ? (Date.parse(end) - Date.parse(start)) / DAY : null;
export const key = (s, b) => s + '/' + b;

export function matchBills(rows, votes) {
  const byBill = new Map();
  for (const row of rows) {
    const [bill, ...title] = row[0].split(' · ');
    if (!session.test(row[1]) || !code.test(bill)) continue;
    const id = key(row[1], bill);
    if (byBill.has(id)) throw Error('Ambiguous bill number');
    byBill.set(id, {id, bill, title: title.join(' · '), session: row[1], row, votes: []});
  }
  const seen = new Set();
  for (const vote of votes) {
    const entry = byBill.get(key(vote.session, vote.bill));
    if (!entry) continue;
    const id = key(vote.session, vote.number);
    if (!dated(vote.date) || !/^\d+$/.test(vote.number) || seen.has(id) ||
        !Array.isArray(vote.totals) || vote.totals.length !== 3 ||
        !vote.totals.every(n => Number.isSafeInteger(n) && n >= 0)) throw Error('Invalid division');
    seen.add(id);
    entry.votes.push(vote);
  }
  return [...byBill.values()].filter(b => b.votes.length).sort((a, b) =>
    b.votes.length - a.votes.length || a.id.localeCompare(b.id, 'en', {numeric: true}));
}

export function timeline({bill, row, votes}) {
  const dates = new Map();
  function day(date) {
    if (!dates.has(date)) dates.set(date, {date, stages: [], votes: []});
    return dates.get(date);
  }
  const [origin, other] = bill.startsWith('S-') ? ['Senate', 'House'] : ['House', 'Senate'];
  let date = row[4];
  if (dated(date)) {
    day(date).stages.push(origin + ' first reading');
    const labels = [origin + ' second reading', origin + ' third reading', other + ' third reading'];
    for (let i = 0; i < labels.length; i++) {
      const interval = row[i + 6];
      if (!Number.isSafeInteger(interval) || interval < 0) break;
      date = iso(Date.parse(date) + interval * DAY);
      day(date).stages.push(labels[i]);
    }
  }
  if (dated(row[5])) day(row[5]).stages.push('Royal assent');
  for (const vote of votes) day(vote.date).votes.push(vote);
  for (const d of dates.values()) d.votes.sort((a,b) => b.number - a.number);
  return [...dates.values()].sort((a,b) => a.date.localeCompare(b.date));
}
