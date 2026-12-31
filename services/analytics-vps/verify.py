"""Rebuild the public count from the local mirror, without calling D1.

The UTC review mirrors reviewWindows, distributedWindows and siteCounterReview
in services/cloudflare-visitor. This deliberately uses another implementation
and the short-lived minute counters, never the saved D1 deductions as inputs.
Only aggregate comparisons survive expiry of the minute rows.
"""
from collections import defaultdict
from datetime import timedelta, timezone
import json
import re

DAY = 1440
EXCLUDED = {"noticeguide", "pwncheck-kanon"}
UNKNOWN = {None, "", "Unknown", "Other"}
MINUTES = ("count_minutes", "detail_minutes", "use_minutes", "action_reach_minutes")
DAILY = ("counts", "use_days", "action_days", "counter_days", "counter_snapshot")
DEDUCTIONS = ("toolShort", "toolDistributed", "siteShort", "siteDistributed")
COUNTER = ("eligible", *DEDUCTIONS)
TOTALS = ("raw", "screeningCoverage", "screened", "navigationCoverage", "eligible", "reloads")
MEASURES = ("total", "screened", "included", "known", "opened", "refreshed")


def _runs(rows):
    """Group within a browser family. A pause of over eight minutes ends a run."""
    run = []
    for row in sorted(rows, key=lambda item: item[0]):
        if run and row[0] - run[-1][0] > 8:
            yield run
            run = []
        run.append(row)
    if run:
        yield run


def _review(groups, presses, actions):
    short, distributed = set(), set()
    families = defaultdict(list)
    for key, times in groups.items():
        for minute, (_, browser, _) in times.items():
            if not browser:
                continue
            n = p = 0
            networks = set()
            for m in range(minute, minute + 3):
                p += presses.get((key, m), 0)
                if m not in times:
                    continue
                views, family, ids = times[m]
                if family != browser:
                    break
                n += views
                networks.update(ids)
                uniform = n >= 8 and p in (0, n)
                near = n >= 16 and p in (1, n - 1) and len(networks) >= 4 and browser not in UNKNOWN
                if uniform or near:
                    short.update((key, k) for k in range(minute, m + 1))
        if sum(row[0] for m, row in times.items() if (key, m) not in short) < 10:
            continue
        for m, (n, browser, ids) in times.items():
            if (key, m) in short or not ids or browser in UNKNOWN:
                continue
            if any(presses.get((key, t), 0) or (key, t) in actions for t in range(m - 3, m + 4)):
                continue
            families[m // DAY, browser].append((m, key, n, ids))

    for family in families.values():
        for run in _runs(family):
            if len(run) < 24:
                continue
            tools = defaultdict(list)
            for row in run:
                tools[row[1]].append(row)
            large = {}
            for key, rows in tools.items():
                n = sum(row[2] for row in rows)
                if n >= 10 and len(rows) >= 8 and len({v for row in rows for v in row[3]}) >= 8:
                    large[key] = n
            if len(large) < 3 or sum(large.values()) < 60 or sum(n >= 20 for n in large.values()) < 2:
                continue
            rows = [r for r in run if r[1] in large]
            if rows[-1][0] - rows[0][0] >= 20 and len({v for row in rows for v in row[3]}) >= 30:
                distributed.update((key, m) for m, key, _, _ in rows)
    return short, distributed


def _site_near_wave(pages, short, distributed, tools, wave, start, end):
    # Several pages in one minute can share a browser but cannot independently
    # establish network diversity. Only use single-page evidence for thresholds.
    near = {(tools[key][m][1], t) for key, m in wave if start <= m < end
            for t in range(m - 8, m + 9)}
    for key, times in pages.items():
        families = defaultdict(list)
        for m, (views, browser, ids) in times.items():
            if start <= m < end and (key, m) not in short and (key, m) not in distributed and (browser, m) in near:
                families[browser].append((m, views, ids))
        for family in families.values():
            for run in _runs(family):
                active = [r for r in run if r[2]]
                if (len(active) >= 8 and sum(r[1] for r in active) >= 10
                        and len({v for row in active for v in row[2]}) >= 8):
                    distributed.update((key, row[0]) for row in run)


def _replay(db, start, end, closed):
    # Midnight context must match ranking-history.js exactly. Count only the
    # date itself and never include activity beyond the chosen cutoff.
    bounds = (start - 4, end + 2 if closed else end)
    tools, pages = defaultdict(dict), defaultdict(dict)
    site, page_minutes = {}, defaultdict(dict)
    detail = db.execute("""
        SELECT minute,tool,asn,browser,views FROM detail_minutes
        WHERE minute>=? AND minute<? AND reason='clear' AND nav IN ('navigate','history')
        ORDER BY minute,tool,asn""", bounds)
    for m, key, asn, browser, n in detail:
        if key in EXCLUDED:
            continue
        times = site if key == "site" else tools[key]
        prior, family, ids = times.get(m, (0, browser, set()))
        if key == "site" or (asn > 0 and len(ids) < 4):
            ids.add(asn)
        times[m] = (prior + n, browser if family == browser else None, ids)
    for m, page, n in db.execute("""
        SELECT minute,experiment,sum(opened) FROM count_minutes
        WHERE minute>=? AND minute<? AND type='pageview' AND tool='site' AND opened>0
        GROUP BY minute,experiment""", bounds):
        page_minutes[m][page] = n
    for m, entries in page_minutes.items():
        views, browser, ids = site.get(m, (0, None, set()))
        if browser in UNKNOWN or views != sum(entries.values()) or not ids or min(ids) <= 0:
            continue
        networks = set(sorted(ids)[:4]) if len(entries) == 1 else set()
        for page, n in entries.items():
            if re.fullmatch("[a-f0-9]{16}", page):
                pages[page][m] = (n, browser, networks)

    presses = {(key, m): n for m, key, n in db.execute(
        "SELECT minute,tool,views FROM use_minutes WHERE minute>=? AND minute<?", bounds)}
    actions = {(key, m) for m, key in db.execute(
        "SELECT minute,tool FROM action_reach_minutes WHERE minute>=? AND minute<? AND measured>0", bounds)}
    short, wave = _review(tools, presses, actions)
    page_short, page_wave = _review(pages, {}, set())
    _site_near_wave(pages, page_short, page_wave, tools, wave, start, end)

    def deduction(groups, flags):
        return sum(groups[key][m][0] for key, m in flags if start <= m < end and m in groups[key])

    sums = ",".join("coalesce(sum(" + col + "),0)" for col in MEASURES)
    totals = db.execute("SELECT " + sums + " FROM count_minutes "
                        "WHERE minute>=? AND minute<? AND type='pageview'", (start, end)).fetchone()
    result = dict(zip(TOTALS, totals))
    result.update(toolShort=deduction(tools, short), toolDistributed=deduction(tools, wave),
                  siteShort=deduction(pages, page_short), siteDistributed=deduction(pages, page_wave))
    result["kept"] = result["eligible"] - sum(result[k] for k in DEDUCTIONS)
    return result


def _disagreements(db, start, end, day):
    """Compare by tool and page, so opposite errors cannot cancel out."""
    pairs = (
        ("counts", "count_minutes", "tool,experiment,variant", MEASURES, " AND type='pageview'"),
        ("use_days", "use_minutes", "tool", ("views",), ""),
        ("action_days", "action_reach_minutes", "tool", ("opens", "measured"), ""),
    )
    errors = []
    for days, minutes, keys, cols, where in pairs:
        select = "SELECT " + keys + "," + ",".join("sum(" + k + ")" for k in cols)
        group = where + " GROUP BY " + keys + " ORDER BY " + keys
        left = db.execute(select + " FROM " + days + " WHERE day=?" + group, (day,)).fetchall()
        right = db.execute(select + " FROM " + minutes + " WHERE minute>=? AND minute<?" + group,
                           (start, end)).fetchall()
        if list(map(tuple, left)) != list(map(tuple, right)):
            errors.append(days)
    # A network or browser absent from a grouped detail row is legitimate.
    # Missing eligible detail would silently hide bursts, so flag it separately.
    def eligible(table, field, where):
        rows = db.execute("SELECT minute,tool,sum(" + field + ") FROM " + table
                          + " WHERE minute>=? AND minute<? AND " + where + " GROUP BY minute,tool", (start, end))
        return {(m, tool): count for m, tool, count in rows if tool not in EXCLUDED}

    expected = eligible("count_minutes", "opened", "type='pageview' AND opened>0")
    if expected != eligible("detail_minutes", "views", "reason='clear' AND nav IN ('navigate','history')"):
        errors.append("detail_minutes")
    return errors


def _snapshot(db):
    columns = ",".join(COUNTER)
    snapshot = db.execute("SELECT checked,first,last," + columns + ",kept FROM counter_snapshot WHERE id=1").fetchone()
    if not snapshot:
        return "waiting"
    totals = db.execute("SELECT max(checked),min(day),max(day)," + ",".join(
        "sum(" + field + ")" for field in COUNTER) + " FROM counter_days").fetchone()
    if totals[0] is None or totals[0] > snapshot[0] or totals[2] != snapshot[2]:
        return "waiting"
    # A quiet day can roll the snapshot stamp ahead without a new counter row.
    same = tuple(snapshot[1:-1]) == tuple(totals[1:])
    if snapshot[0] != totals[0] and not same:
        return "waiting"
    expected = totals[3] - sum(totals[4:])
    return "match" if same and expected == snapshot[-1] >= 0 else "mismatch"


def _compare(db, now):
    end = int(now.timestamp() // 60) // DAY * DAY
    start = end - DAY
    day = (now.date() - timedelta(days=1)).isoformat()
    result = dict(day=day, status="waiting", snapshot="waiting")
    tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"history_state", *MINUTES}.issubset(tables):
        return dict(result, reason="Waiting for the first minute sync")
    state = {name: (first, through) for name, first, through in db.execute(
        "SELECT name,first,through FROM history_state")}
    if not all(name in state for name in MINUTES):
        return dict(result, reason="Waiting for all minute counters")
    earliest = max(state[name][0] for name in MINUTES)
    through = min(state[name][1] for name in MINUTES)
    if earliest <= end - 4 and through > end:
        result["today"] = dict(day=now.date().isoformat(), through=through, **_replay(db, end, through, False))
    if earliest > start - 4 or through < end + 2:
        return dict(result, reason="Waiting for a full UTC date including midnight context")
    if "history_gap" in tables and any(
            row[0] in MINUTES for row in db.execute(
                "SELECT name FROM history_gap WHERE first<? AND through>?", (end + 2, start - 4))):
        return dict(result, reason="Incomplete minute history for this UTC date")
    if not all(name in tables and name in state and state[name][1] >= end + 2 for name in DAILY):
        return dict(result, reason="Waiting for the closed daily tables")
    if "history_backfill" in tables and db.execute(
            "SELECT 1 FROM history_backfill WHERE name='counter_days'").fetchone():
        return dict(result, reason="Waiting for the initial daily counter history")
    row = db.execute("SELECT " + ",".join(COUNTER) + " FROM counter_days WHERE day=? AND sealed=1",
                     (day,)).fetchone()
    if not row:
        return dict(result, reason="Waiting for the sealed D1 date")
    result["snapshot"] = _snapshot(db)
    if result["snapshot"] == "waiting":
        return dict(result, reason="Waiting for aligned D1 snapshot and daily rows")
    expected = dict(zip(COUNTER, row))
    actual = _replay(db, start, end, True)
    errors = _disagreements(db, start, end, day)
    errors += [name for name in COUNTER if actual[name] != expected[name]]
    if result["snapshot"] != "match":
        errors.append("counter_snapshot")
    if not actual["raw"] and not errors:
        return dict(result, reason="Missing pageview coverage")
    result.update(local=actual, d1=expected, differences=errors)
    if errors:
        return dict(result, status="mismatch", reason="Check " + ", ".join(errors))
    return dict(result, status="match", reason="Closed UTC date and counter snapshot agree")


def check(conn, now):
    """Return aggregate diagnostics, recording at most one comparison per day."""
    if now.utcoffset() is None:
        raise ValueError("Expected timezone-aware time")
    now = now.astimezone(timezone.utc)
    report = _compare(conn, now)
    conn.execute("""CREATE TABLE IF NOT EXISTS vps_parity(
        day TEXT PRIMARY KEY, status TEXT NOT NULL, checked INTEGER NOT NULL, details TEXT NOT NULL
        ) WITHOUT ROWID""")
    if report["status"] != "waiting":
        details = {k: v for k, v in report.items() if k != "today"}
        conn.execute("""INSERT INTO vps_parity(day,status,checked,details) VALUES(?,?,?,?)
            ON CONFLICT(day) DO UPDATE SET status=excluded.status,checked=excluded.checked,details=excluded.details
            WHERE vps_parity.checked<=excluded.checked""",
                     (report["day"], report["status"], int(now.timestamp() // 60), json.dumps(details)))
    streak = 0
    for day, status in conn.execute("SELECT day,status FROM vps_parity WHERE day<=? ORDER BY day DESC",
                                    (report["day"],)):
        if status != "match" or day != (now.date() - timedelta(days=streak + 1)).isoformat():
            break
        streak += 1
    return dict(report, matchedDays=streak)
