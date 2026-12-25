-- Independent of all browser counters. No expiry, no raw requests.
CREATE TABLE IF NOT EXISTS edge_days (
  day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, limited INTEGER NOT NULL,
  packed TEXT NOT NULL, published TEXT, summary TEXT
) WITHOUT ROWID;
-- One resumable full-analytics replacement while limited data remains visible.
CREATE TABLE IF NOT EXISTS edge_repairs (
  day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, packed TEXT NOT NULL
) WITHOUT ROWID;
-- Only the latest heartbeat and an allowlisted outcome, for troubleshooting.
CREATE TABLE IF NOT EXISTS edge_clock (
  id INTEGER PRIMARY KEY CHECK(id=1), tick_ms INTEGER NOT NULL, result TEXT NOT NULL
);
-- Feed cursors are part of the packed day. This index schedules retries.
CREATE TABLE IF NOT EXISTS edge_signal_state (
  day TEXT PRIMARY KEY, through_ms INTEGER NOT NULL, checked_ms INTEGER NOT NULL, status TEXT NOT NULL
) WITHOUT ROWID;
