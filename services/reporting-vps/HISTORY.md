# Private VPS history

Run as root on the reporting host after upgrading. Both commands read a local snapshot. They need no API keys and make no requests to D1. The SQL reader uses the reporting container's Node runtime. The traffic reader drops privileges to the service account and opens SQLite in read-only mode.

```bash
cd /opt/coolcode-reporting
python3 -I history.py qps 1h
python3 -I history.py traffic
```

All times are UTC. Start times are inclusive and end times are exclusive. For example, to investigate a spike, compare the same date across reports, then narrow the query to its busiest minute.

```bash
python3 -I history.py traffic 2027-01-01
python3 -I history.py traffic 2027-01-01 --tool lightkeeper
python3 -I history.py qps 2027-01-01
python3 -I history.py qps 2027-01-01T10
python3 -I history.py qps 2027-01-01T10:46
```

Dates before installation may have aggregate data only. Replace the example date with one that has per-second measurements.

## What the SQL meter counts

Queries per second (QPS) counts successful prepared statement executions on the live receiver's `reports.sqlite` and `inbox.sqlite` connections. The separate `operations.sqlite` connection contributes to current storage figures only. One visit can cause many statements. Health checks and other background work count too. Direct SQL scripts, separate admin shell processes and the meter's own archive operations are excluded from the statement count. Errors count preparation and execution failures separately. Returned rows exclude unseen scans. SQLite's change counter includes triggers, direct changes and work later rolled back. These figures use different units from D1 billing.

The combined peak is the highest simultaneous total across both databases. The average divides timed statements by observed seconds. Peaks and averages exclude older aggregate measurements. The latest bin is usually partial. Compare the saved time and seconds observed with the requested interval.

| Selection | CSV interval |
|---|---|
| `1h` or `YYYY-MM-DDTHH` | One minute |
| `24h` or `YYYY-MM-DD` | Fifteen minutes |
| `7d` | One hour |
| `30d` or `365d` | One day |
| `all` | One or more whole days, at most 365 bins |
| `YYYY-MM-DDTHH:MM` | One second |

Relative windows include the current bin. The first migration copies available daily and quarter-hour totals at their original resolution. The old files held up to 90 days of daily totals and 48 hours of quarter-hours. A daily total can therefore survive even when drilling into its date finds no quarter-hours.

The permanent SQL archive lives in `inbox.sqlite`. Table `_cc_workload_minutes` packs numeric per-second measurements into compressed minute records, `_cc_workload_rollups` stores daily and quarter-hour totals, and `_cc_workload_meta` tracks recording dates. It stores no SQL text, query values or individual event IDs. The receiver normally flushes every 30 seconds, before backup and on orderly shutdown. A crash can lose unflushed measurements. Persistent archive failures retain up to 900 pending seconds in memory before discarding the oldest samples. Check the receiver logs for warnings.

## What the traffic archive counts

The traffic report reads raw browser pageviews for completed minutes, including automation and repeat visits. It defaults to today. A site-wide second uses the receiver's timing data. That clock can differ from the minute assigned to a pageview. A site-wide HTTP total appears separately only when a valid Cloudflare summary matches both boundaries exactly. HTTP requests can include assets and crawlers. Treat sampled or limited data accordingly.

Each minute has six possible health checks, one per ten-second slot. Mask 63 means all six ran while the receiver was ready. This indicates receiver health and cannot prove that every browser sent its event. Recorded counts survive even when health is unknown. A minute with no pageview row counts as quiet only when all checks passed and the selected scope has a recorded pageview on the date. Otherwise the count stays unknown.

The report checks every five-minute window entirely inside the selected day with all 30 checks present, choosing the earliest tie. It compares that peak with the five minutes immediately before it, even across midnight. Missing checks leave the comparison unknown. Allow at least five complete minutes after upgrading. Old records have no retroactive health checks.

Table `_cc_stat_minutes` in `reports.sqlite` preserves available tool-minute aggregates, `_cc_stat_seconds` holds site-wide recorded pageviews by second and `robot_minute_health` holds the masks. Existing retained data seeds these archives once. Both SQLite files are part of the receiver backup. These archive tables have no automatic expiry. Keep verified copies off the host.

## Export private CSV

Use a fresh private directory outside the web root. The CSV goes to standard output. A blank field means no measurement was available.

```bash
cd /opt/coolcode-reporting
umask 077
out=$(mktemp -d /root/coolcode-history.XXXXXXXX)
python3 -I history.py qps 24h --csv > "$out/sql.csv"
python3 -I history.py traffic 2027-01-01 --tool lightkeeper --csv > "$out/tool.csv"
printf '%s\n' "$out"
```

- `cc_sql_v1` has one row per interval and database, plus a combined row. Avoid summing the combined row with its components. `legacy` marks bins containing older aggregate data. `exactStatements` counts only statements timed to a second.
- `cc_traffic_v1` has one row per completed minute, including gaps. Bit 0 of `health_mask` covers seconds 0–9 and bit 5 covers 50–59. Fields include raw pageviews, clicks and impressions. The remaining fields overlap. `screened` counts classified views, `included` passed the initial automation checks, `known` has navigation information, `opened` qualified before burst exclusions, and `refreshed` identifies clear reloads. `action-enabled` and `first-action` show separately recorded interaction metrics. Sparse metrics stay blank where no row exists.
