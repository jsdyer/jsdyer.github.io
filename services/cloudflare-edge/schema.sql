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
-- Private service usage. A NULL group is unavailable, not a measured zero.
CREATE TABLE IF NOT EXISTS edge_resource_days (
  day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL,
  batches INTEGER, read_queries INTEGER, write_queries INTEGER,
  rows_read INTEGER, rows_written INTEGER,
  invocations INTEGER, subrequests INTEGER,
  CHECK (batches IS NOT NULL OR invocations IS NOT NULL)
) WITHOUT ROWID;

-- Optional companion to a closed HTTP day. Keep the reviewed replay separate
-- from the rolling detector so an ordinary daily refresh never replaces it.
CREATE TABLE IF NOT EXISTS edge_trails (
  day TEXT PRIMARY KEY, runs TEXT, replay TEXT
) WITHOUT ROWID;

-- Explicit numeric HTTP Host suffixes only. The private daily totals are
-- [suffix,count] pairs. Only a complete five-day block has a public summary.
CREATE TABLE IF NOT EXISTS edge_port_days (
  day TEXT PRIMARY KEY, sampled INTEGER NOT NULL CHECK(sampled IN (0,1)),
  requests INTEGER NOT NULL CHECK(requests>=0),
  peak_distinct INTEGER NOT NULL CHECK(peak_distinct BETWEEN 0 AND requests),
  totals TEXT NOT NULL, published TEXT
) WITHOUT ROWID;

-- The 60-day transport window never deletes any observations.
CREATE TABLE IF NOT EXISTS edge_study_editions (
  day TEXT PRIMARY KEY, first_ms INTEGER NOT NULL, checked_ms INTEGER NOT NULL,
  edition TEXT NOT NULL, changed INTEGER NOT NULL
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS edge_study_days (
  day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, packed TEXT NOT NULL,
  published TEXT
) WITHOUT ROWID;
-- Supporting evidence only. Never joined to the public projections.
CREATE TABLE IF NOT EXISTS edge_study_sources (
  day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, packed TEXT NOT NULL,
  finished INTEGER NOT NULL
) WITHOUT ROWID;

-- Independent, append-only once sealed. No raw traffic or client identifiers.
CREATE TABLE IF NOT EXISTS edge_behaviour_days (
  day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL,
  packed TEXT NOT NULL, published TEXT
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS edge_catalogue_arrivals (
  observed_ms INTEGER PRIMARY KEY, additions TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS edge_comparisons (
  day TEXT PRIMARY KEY, reviewed TEXT NOT NULL
) WITHOUT ROWID;
-- Private supporting evidence for reviewed case files, never queried by a public handler.
CREATE TABLE IF NOT EXISTS edge_case_evidence (
  day TEXT NOT NULL, study TEXT NOT NULL, packed TEXT NOT NULL,
  PRIMARY KEY (day,study)
) WITHOUT ROWID;

-- Only the authenticated visitor service reads these small, unmasked summaries.
CREATE TABLE IF NOT EXISTS edge_behaviour_private (
  day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, previous_ms INTEGER NOT NULL,
  summary TEXT NOT NULL
) WITHOUT ROWID;

-- Permanent signal series. An optional, partial first-day supplement contains
-- only reduced counters observed before the live detector was installed.
CREATE TABLE IF NOT EXISTS edge_pattern_days (
  day TEXT PRIMARY KEY, supplement TEXT, published TEXT
) WITHOUT ROWID;
-- Independent editorial approvals, separate from private edge_case_evidence.
CREATE TABLE IF NOT EXISTS edge_pattern_cases (
  id TEXT PRIMARY KEY, day TEXT NOT NULL, reviewed TEXT NOT NULL
) WITHOUT ROWID;
-- Owner-only checkpoints retain matches that stopped qualifying before close.
CREATE TABLE IF NOT EXISTS edge_pattern_private (
  day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, summary TEXT NOT NULL
) WITHOUT ROWID;

-- Reviewed sample windows held until their associated UTC day is public.
CREATE TABLE IF NOT EXISTS edge_worker_windows (
  day TEXT PRIMARY KEY, packet TEXT NOT NULL
) WITHOUT ROWID;

-- Private only. No query strings, raw request logs, visitor or session keys.
CREATE TABLE IF NOT EXISTS edge_sharing_days (
  day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, summary TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS edge_ai_sample_days (
  day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, summary TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS sharing_records (
  day TEXT NOT NULL, code TEXT NOT NULL, domain TEXT, office INTEGER,
  views INTEGER NOT NULL, PRIMARY KEY(day,code)
) WITHOUT ROWID;
-- Separate from the provider sample. A code identifies a daily aggregate only.
CREATE TABLE IF NOT EXISTS sharing_ai_counts (
  day TEXT NOT NULL, code TEXT NOT NULL, service TEXT NOT NULL, signal TEXT NOT NULL,
  tool TEXT NOT NULL, path TEXT NOT NULL, country TEXT NOT NULL,
  opens INTEGER NOT NULL, eligible INTEGER NOT NULL, actions INTEGER NOT NULL,
  PRIMARY KEY(day,code)
) WITHOUT ROWID;
