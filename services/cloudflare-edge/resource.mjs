import {DAY, dayOf, iso} from './history.mjs';

// Use the existing account-scoped Analytics SQL binding. Match a database
// locally, before asking for any of its metrics. No ID goes into storage.
const reportsDigest = 'f135a58873f3dc84cafcc43d30c0e0e8fa6b9ebc5884aa704def84a1c643f7e7';
const outageDigest = '708a161f0fb5ab0a8b2424db7ff20b19135e41990d8ae1fee73c217fddb65444';
// Keep January 2 on the reporting series even if both stores were used.
// The boundary belongs to the UTC day measured, including during catch-up.
const firstOutageDay = '2027-01-03T00:00:00.000Z';
const within = 'WHERE timestamp >= $start AND timestamp < $end';
const identifiers = `SELECT databaseId FROM events.d1BackendRequest
  ${within} GROUP BY databaseId LIMIT 64`;
const database = `SELECT COUNT(*) AS batches, SUM(readQueries) AS readQueries,
  SUM(writeQueries) AS writeQueries, SUM(rowsRead) AS rowsRead, SUM(rowsWritten) AS rowsWritten
  FROM events.d1BackendRequest ${within} AND databaseId = $db`;
const visitor = `SELECT COUNT(*) AS invocations, SUM(subrequests) AS subrequests
  FROM events.workersInvocations ${within} AND scriptName = $script`;

async function resourceId(sql, params) {
  const wanted = params.start < firstOutageDay ? reportsDigest : outageDigest;
  const {data} = await sql.query({query: identifiers, params});
  if (!Array.isArray(data) || data.length > 64) return null;
  for (const row of data) {
    const id = row?.databaseId;
    if (typeof id !== 'string' || !/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(id)) continue;
    const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(id.toLowerCase()));
    const digest = Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('');
    if (digest === wanted) return id;
  }
  return null;
}

function count(value) {
  if (typeof value === 'string' && /^\d+$/.test(value)) value = Number(value);
  if (!Number.isSafeInteger(value) || value < 0) throw Error('Invalid count');
  return value;
}

async function totals(sql, query, params, fields) {
  const {data} = await sql.query({query, params});
  if (!Array.isArray(data) || data.length !== 1) return null;
  const values = fields.map(field => count(data[0][field]));
  // An empty source can mean the provider no longer covers that day.
  // Keep it unknown rather than archiving a permanent zero.
  return values[0] > 0 ? values : null;
}

async function reporting(sql, params) {
  const db = await resourceId(sql, params);
  if (!db) return null;
  return totals(sql, database, {...params, db},
    ['batches', 'readQueries', 'writeQueries', 'rowsRead', 'rowsWritten']);
}

// Only fill an absent source. Overlapping alarms cannot replace either
// successful reading or add the day's totals a second time.
const save = `INSERT INTO edge_resource_days
  (day,captured_ms,batches,read_queries,write_queries,rows_read,rows_written,invocations,subrequests)
  VALUES(?,?,?,?,?,?,?,?,?)
  ON CONFLICT(day) DO UPDATE SET captured_ms=excluded.captured_ms,
    batches=COALESCE(batches,excluded.batches), read_queries=COALESCE(read_queries,excluded.read_queries),
    write_queries=COALESCE(write_queries,excluded.write_queries), rows_read=COALESCE(rows_read,excluded.rows_read),
    rows_written=COALESCE(rows_written,excluded.rows_written), invocations=COALESCE(invocations,excluded.invocations),
    subrequests=COALESCE(subrequests,excluded.subrequests)
  WHERE (batches IS NULL AND excluded.batches IS NOT NULL)
     OR (invocations IS NULL AND excluded.invocations IS NOT NULL)`;

async function capture(env, day, existing, now) {
  const sql = env.ANALYTICS_SQL;
  const params = {start: iso(Date.parse(day)), end: iso(Date.parse(day) + DAY)};
  const [db, worker] = await Promise.all([
    existing?.batches != null ? null : reporting(sql, params).catch(() => null),
    existing?.invocations != null ? null : totals(sql, visitor,
      {...params, script: 'coolcode-visitor-api'}, ['invocations', 'subrequests']).catch(() => null),
  ]);
  if (db || worker) {
    await env.ARCHIVE.prepare(save).bind(day, now,
      ...(db ?? [null, null, null, null, null]), ...(worker ?? [null, null])).run();
  }
  return (db || existing?.batches != null) && (worker || existing?.invocations != null);
}

const hour = 3600000;
const key = 'resource-wake-v1';

// The existing timer also wakes for HTTP collection. Keep just the next
// resource check and retry times in its private storage to avoid polling D1.
export async function archiveResources(env, storage, now = Date.now()) {
  if (!env.ANALYTICS_SQL?.query) return;
  const today = now - now % DAY;
  if (now < today + hour) return;
  const state = await storage.get(key);
  if (state?.next > now) return;
  const tomorrow = today + DAY + hour;
  const retry = {};
  let next = tomorrow;
  try {
    const {results} = await env.ARCHIVE.prepare(
      'SELECT day,batches,invocations FROM edge_resource_days WHERE day>=? AND day<?'
    ).bind(dayOf(today - 7 * DAY), dayOf(today)).all();
    const previous = new Map(results.map(row => [row.day, row]));
    let attempted = false;
    for (let ago = 1; ago <= 7; ago++) {
      const day = dayOf(today - ago * DAY);
      const row = previous.get(day);
      if (row?.batches != null && row?.invocations != null) continue;
      if (state?.retry?.[day] > now) retry[day] = state.retry[day];
      else if (!attempted) {
        attempted = true;
        if (!await capture(env, day, row, now)) retry[day] = now + 6 * hour;
      } else {
        // Catch up one day at a time, without delaying HTTP collection.
        next = Math.min(next, now + 10 * 60000);
      }
    }
    next = Math.min(next, ...Object.values(retry));
  } catch {
    // A missing table or a D1 outage must not flood the next timer ticks.
    await storage.put(key, {next: now + 6 * hour, retry: state?.retry ?? {}});
    throw Error('Resource history unavailable');
  }
  await storage.put(key, {next, retry});
}
