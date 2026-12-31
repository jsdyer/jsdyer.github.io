"""Private, pull-only traffic history replica. No remote DDL or mutations.

The explicit projections below are the data inventory. Keep D1 source tables in
place. Never discover and copy unrelated tables, keys, sessions, private reports,
anonymous membership maps, or exclusion rules. Local-only state is prefixed
history_. All times in that state are integer UTC minutes, intervals [first, through).
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import json

DAY = 1440
RETENTION = 2 * DAY
SETTLE = 2
OVERLAP = 3
PAGE = 350
TOTALS = 'total screened included known opened refreshed'
SIGNALS = 'measured checked verified declared automated'
DETAIL = 'raw clear opens reloads'
DEDUCTIONS = 'eligible toolShort toolDistributed siteShort siteDistributed'

# Table -> primary key in source order, then only the permitted non-key fields.
# The four primary minute series are enough to re-run the public filter locally.
MINUTES = {
    'count_minutes': ('minute tool experiment variant type', TOTALS),
    'detail_minutes': ('minute tool asn browser reason nav', 'views'),
    'use_minutes': ('minute tool', 'views'),
    'action_reach_minutes': ('minute tool', 'opens measured'),
    'owner_counter_minutes': ('minute tool', 'opens actions'),
    'crawler_minutes': ('minute tool family status', 'views'),
    'unusual_minutes': ('minute kind', 'views'),
    'automation_minutes': ('minute', SIGNALS),
    'agent_minutes': ('minute tool label', DETAIL),
    'region_minutes': ('minute bucket', 'label ' + DETAIL),
    'open_minutes': ('minute tool experiment', 'measured total flagged reloads'),
    'screened_minutes': ('minute tool experiment', 'measured total'),
}
DAYS = {
    'counts': ('day tool experiment variant type', TOTALS),
    'counter_days': ('day', 'checked sealed ' + DEDUCTIONS),
    'distributed_reviews': ('day', 'checked sealed report evidence overlay'),
    'growth_history': ('day', 'summary'),
    'growth_tool_history': ('day', 'summary'),
    'open_days': ('day tool experiment', 'measured total flagged reloads'),
    'screened_days': ('day tool experiment', 'measured total'),
    'action_days': ('day tool', 'opens measured'),
    'use_days': ('day tool', 'views'),
    'crawler_rollups': ('day tool family status', 'views'),
    'crawler_days': ('day family status', 'views'),
    'crawler_tool_days': ('day tool family status', 'views'),
    'agent_days': ('day label', DETAIL),
    'region_days': ('day bucket', 'label ' + DETAIL),
    'asn_days': ('day asn', DETAIL),
    'country_days': ('day bucket', 'label total'),
    'network_days': ('day code', 'views'),
    'bot_days': ('day family', 'views verified'),
    'automation_days': ('day', SIGNALS),
    'source_days': ('day code', 'site total'),
    'ai_referral_days': ('day service signal', 'opens automated'),
    'search_referral_days': ('day source', 'total opens actions'),
    'audience_days': ('day segment', 'views occupied'),
    'audience_rollups': ('day', 'measured live ' + ' '.join(
        f'{s}_views {s}_occupied' for s in ('clear', 'access', 'canada', 'canadaAccess'))),
    'visit_days': ('day', 'first_seen return_seen ' + ' '.join(
        f'{s}_starts {s}_seconds' for s in ('google', 'googleOther', 'duckduckgo', 'bing', 'other'))),
    'question_days': ('day tool target', 'shown followed'),
    'tool_activity_daily': ('day tool dimension feature value', 'total'),
    'old_web_daily': ('day experience dimension value', 'total'),
    'unusual_days': ('day kind', 'views'),
    'owner_past_totals': ('day tool', 'opens actions covered separate'),
    'owner_counter_days': ('day', 'summary'),
    'ranking_history': ('period day', 'summary'),
    # Incident IDs are the UTC minute followed by '-' and the approved tool key.
    'traffic_incidents': ('id', 'first summary minutes'),
}
SINGLE = {
    'public_page_totals': ('id', 'stamp split past pastIncluded'),
    'counter_snapshot': ('id', 'checked first last ' + DEDUCTIONS + ' kept'),
    'traffic_archive_state': ('id', 'first through checked gaps'),
    **{name: ('id', 'first_minute') for name in (
        'count_coverage', 'detail_start', 'open_start', 'screening_start',
        'action_reach_start', 'crawler_start', 'crawler_tool_start', 'agent_start',
        'unusual_start', 'action_upgrade')},
}
TABLES = {**MINUTES, **DAYS, **SINGLE}
CORE = ('count_minutes', 'detail_minutes', 'use_minutes', 'action_reach_minutes',
        'counts', 'counter_days', 'counter_snapshot', 'distributed_reviews',
        'growth_history', 'growth_tool_history', 'open_days', 'screened_days',
        'action_days', 'use_days', 'count_coverage', 'detail_start',
        'open_start', 'screening_start', 'action_reach_start')
REVIEW = {'counter_days', 'distributed_reviews', 'growth_history', 'growth_tool_history'}
TEXT = set('split day tool experiment variant type browser reason nav family status kind label '
           'bucket code source segment site service signal target dimension feature value '
           'experience period report evidence summary minutes'.split())


def _columns(name):
    pk, values = TABLES[name]
    return pk.split(), (pk + ' ' + values).split()


def initialize(conn):
    """Create the replica only on the VPS. No dynamic SQL from source metadata."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS history_state(
            name TEXT PRIMARY KEY, first INTEGER NOT NULL, through INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS history_gap(
            name TEXT, first INTEGER, through INTEGER, PRIMARY KEY(name,first));
        CREATE TABLE IF NOT EXISTS history_backfill(name TEXT PRIMARY KEY, boundary TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS history_missing(name TEXT PRIMARY KEY, checked INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS history_cursor(
            name TEXT, phase TEXT, stamp INTEGER, lower_bound, upper_bound, tail TEXT,
            PRIMARY KEY(name,phase));
    """)
    for name in TABLES:
        key, fields = _columns(name)
        text = TEXT
        if name == 'counter_snapshot':
            text = TEXT | {'first', 'last'}
        elif name == 'traffic_incidents':
            text = TEXT | {'id'}
        columns = ','.join(f'{c} TEXT' if c in text else f'{c} INTEGER' for c in fields)
        conn.execute(f'CREATE TABLE IF NOT EXISTS {name} ({columns},'
                     f'PRIMARY KEY({",".join(key)})) WITHOUT ROWID')
    for unit, source in [('day', 'counts'), ('minute', 'count_minutes')]:
        conn.executescript(f"""
          CREATE VIEW IF NOT EXISTS traffic_screened_{unit}s AS
            SELECT {unit},tool,experiment,measured,total FROM screened_{unit}s
            UNION ALL SELECT {unit},tool,experiment,screened,included FROM {source}
              WHERE type='pageview' AND screened>0;
          CREATE VIEW IF NOT EXISTS traffic_open_{unit}s AS
            SELECT {unit},tool,experiment,measured,total,flagged,reloads FROM open_{unit}s
            UNION ALL SELECT {unit},tool,experiment,known,opened,known-opened-refreshed,refreshed
              FROM {source} WHERE type='pageview' AND known>0;
        """)


@contextmanager
def _page(conn):
    # Also support callers using sqlite3 autocommit. Never hold a transaction
    # open during an HTTP request, which may update the budget independently.
    with conn:
        if not conn.in_transaction:
            conn.execute('BEGIN')
        yield


def _minute(now):
    if now.utcoffset() is None:
        raise ValueError('Expected timezone-aware time')
    return int(now.timestamp() // 60)


def _date(m):
    return datetime.fromtimestamp(m * 60, timezone.utc).date().isoformat()


def prune(conn, now):
    """Run even when collection is paused or the API is offline."""
    initialize(conn)
    oldest = _minute(now) - RETENTION
    with _page(conn):
        for name in MINUTES:
            conn.execute(f'DELETE FROM {name} WHERE minute<?', (oldest,))
            conn.execute('UPDATE history_state SET first=min(through,?) WHERE name=? AND first<?',
                         (oldest, name, oldest))
            conn.execute('DELETE FROM history_cursor WHERE name=? AND upper_bound<=?', (name, oldest))
            # The bookmark can include a short-lived network/browser group.
            # Erase an expired key even while the collector is offline.
            row = conn.execute('SELECT tail FROM history_cursor WHERE name=?', (name,)).fetchone()
            if row and json.loads(row[0])[0] < oldest:
                conn.execute('DELETE FROM history_cursor WHERE name=?', (name,))


def _read_page(query, name, lo, hi, tail):
    key, fields = _columns(name)
    where, args = [], []
    column = 'minute' if name in MINUTES else 'id' if name == 'traffic_incidents' else 'day'
    if name in SINGLE:
        where.append('id=1')
    if name == 'ranking_history':
        # The composite index starts with period, not day.
        where.append("period IN ('48h','7d')")
    if tail:
        where.append(f'({",".join(key)})>({",".join("?" for _ in key)})')
        args.extend(tail)
    if lo is not None and (not tail or name == 'ranking_history'):
        where.append(column + '>=?')
        args.append(lo)
    if hi is not None:
        where.append(column + '<?')
        args.append(hi)
    limit = 8 if 'summary' in fields else PAGE
    sql = (f'SELECT {",".join(fields)} FROM {name} WHERE {" AND ".join(where)} '
           f'ORDER BY {",".join(key)} LIMIT {limit}')
    rows = query(sql, args)
    if len(rows) > limit or any(set(row) != set(fields) for row in rows):
        raise ValueError(f'Invalid projection for {name}')
    next_tail = [rows[-1][k] for k in key] if len(rows) == limit else None
    if next_tail and tail and tuple(next_tail) <= tuple(tail):
        raise ValueError('D1 cursor did not advance')
    return rows, next_tail


def _merge(conn, query, name, stamp, lo, hi, past=False):
    """Persist each page and its resume key together. Publish coverage only at EOF.

    Durable traffic rows are additive or replaced at the same primary key.
    Historical backfill never overwrites newer dates. No OFFSET queries.
    """
    phase = 'backfill' if past else 'live'
    cursor = conn.execute('SELECT stamp,lower_bound,upper_bound,tail FROM history_cursor '
                          'WHERE name=? AND phase=?', (name, phase)).fetchone()
    tail = None
    if cursor:
        current = stamp
        stamp, lo, hi, serialized = cursor
        tail = json.loads(serialized)
        if name in MINUTES:
            lo = max(lo, current - RETENTION)
    _, fields = _columns(name)
    insert = (f'INSERT OR REPLACE INTO {name} ({",".join(fields)}) VALUES '
              f'({",".join("?" for _ in fields)})')
    n = 0
    while True:
        rows, next_tail = _read_page(query, name, lo, hi, tail)
        n += len(rows)
        with _page(conn):
            conn.executemany(insert, [tuple(row[k] for k in fields) for row in rows])
            if next_tail:
                conn.execute('INSERT OR REPLACE INTO history_cursor VALUES(?,?,?,?,?,?)',
                             (name, phase, stamp, lo, hi, json.dumps(next_tail)))
            else:
                conn.execute('DELETE FROM history_cursor WHERE name=? AND phase=?', (name, phase))
                if past:
                    conn.execute('DELETE FROM history_backfill WHERE name=?', (name,))
                else:
                    prior = conn.execute('SELECT first,through FROM history_state WHERE name=?',
                                         (name,)).fetchone()
                    first, through = 0, stamp
                    if name in MINUTES:
                        through = hi
                        first = lo
                        if prior and prior[1] >= lo:
                            first = prior[0]
                        elif prior:
                            conn.execute('INSERT OR IGNORE INTO history_gap VALUES(?,?,?)',
                                         (name, prior[1], lo))
                    elif name in DAYS and not prior:
                        conn.execute('INSERT OR IGNORE INTO history_backfill VALUES(?,?)', (name, lo))
                    conn.execute('INSERT OR REPLACE INTO history_state VALUES(?,?,?)',
                                 (name, first, through))
                    conn.execute('DELETE FROM history_missing WHERE name=?', (name,))
        tail = next_tail
        if not tail:
            return n


def _recent(conn, query, name, m):
    row = conn.execute('SELECT through FROM history_state WHERE name=?', (name,)).fetchone()
    last = row[0] if row else None
    if name in MINUTES:
        if row and last >= m - SETTLE:
            return 0
        # Secondary minute dimensions need no frequent polling. A single
        # hourly indexed range retrieves the same data with less overlap.
        if row and name not in CORE and (last + SETTLE) // 60 == m // 60:
            return 0
        lo = max(m - RETENTION, last - OVERLAP if row else 0)
        return _merge(conn, query, name, m, lo, m - SETTLE)
    # Give the UTC date close time to finish before we mark a day complete.
    # On a skipped invocation, restart at the date last known to be mutable.
    old_day = (last - 15) // DAY if row else None
    new_day = (m - 15) // DAY
    # Live calculations read minutes, so aggregate count keys need a
    # separate D1 comparison only after closure and at six-hour checkpoints.
    if row and new_day <= old_day:
        if name in REVIEW or name in ('counter_snapshot', 'public_page_totals', 'traffic_incidents', 'traffic_archive_state'):
            due = last // 60 < m // 60
        elif name in ('counts', 'action_days', 'use_days'):
            due = (last - 15) // 360 < (m - 15) // 360
        else:
            due = False
        if not due:
            return 0
    if name in SINGLE:
        return _merge(conn, query, name, m, None, None)
    # Keep the recent and cold ranges disjoint. A new date or a late close
    # cannot be skipped if the bulk historical import spans several runs.
    floor = old_day if row else new_day - 1
    if name in REVIEW or name == 'search_referral_days':
        floor -= 1
    if name == 'owner_past_totals':
        floor -= 7
    lo = str(floor * DAY) + '-' if name == 'traffic_incidents' else _date(floor * DAY)
    return _merge(conn, query, name, m, lo, None)


def status(conn):
    """A backfill is incomplete until every expected series has a checkpoint."""
    checkpoints = dict(conn.execute('SELECT name,through FROM history_state'))
    pending = set(TABLES) - set(checkpoints)
    pending.update(row[0] for row in conn.execute('SELECT name FROM history_backfill'))
    pending.update(row[0] for row in conn.execute('SELECT name FROM history_cursor'))
    missing = [r[0] for r in conn.execute('SELECT name FROM history_missing ORDER BY name')]
    return {'tables': len(checkpoints), 'through': min(checkpoints.get(k, 0) for k in CORE[:4]),
            'gaps': conn.execute('SELECT count(*) FROM history_gap').fetchone()[0],
            'pending': sorted(pending), 'missing': missing}


def _refresh(conn, query, name, m):
    absent = conn.execute('SELECT checked FROM history_missing WHERE name=?', (name,)).fetchone()
    if absent and absent[0] + DAY > m:
        return 0
    try:
        return _recent(conn, query, name, m)
    except LookupError as exc:
        if name in CORE or isinstance(exc, (KeyError, IndexError)):
            raise
        with _page(conn):
            conn.execute('INSERT OR REPLACE INTO history_missing VALUES(?,?)', (name, m))
        return 0


def _backfill(conn, query, name, m):
    row = conn.execute('SELECT boundary FROM history_backfill WHERE name=? AND '
                       'NOT EXISTS (SELECT 1 FROM history_missing WHERE name=?)', (name, name)).fetchone()
    return _merge(conn, query, name, m, None, row[0], past=True) if row else 0


def sync(conn, query, now):
    """Synchronize with a metered SELECT-only callable; quota exceptions propagate."""
    prune(conn, now)
    m, rows = _minute(now), 0
    # Always give the newest counters and small lifetime reconciliation series
    # first claim on the allowance, including when a cold import spans days.
    for name in CORE:
        rows += _refresh(conn, query, name, m)
    rows += _backfill(conn, query, 'counter_days', m)
    mode = getattr(query, 'set_backfill', None)
    try:
        if mode:
            mode(True)
        # Pull historical originals before auxiliary breakdowns. Paging and
        # bookmarks are independent of the incremental update checkpoints.
        for name in CORE:
            if name in DAYS and name != 'counter_days':
                rows += _backfill(conn, query, name, m)
        for name in TABLES:
            if name not in CORE:
                rows += _refresh(conn, query, name, m)
        for name in DAYS:
            if name not in CORE:
                rows += _backfill(conn, query, name, m)
    finally:
        if mode:
            mode(False)
    return dict(status(conn), rows=rows)
