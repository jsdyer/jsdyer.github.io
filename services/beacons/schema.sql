-- A dedicated database for the unlisted lighthouse trial.
CREATE TABLE IF NOT EXISTS lights (
  id TEXT PRIMARY KEY NOT NULL CHECK (length(id) = 32),
  design TEXT NOT NULL CHECK (length(design) <= 4096),
  edit_hash TEXT NOT NULL CHECK (length(edit_hash) = 64),
  created_ms INTEGER NOT NULL,
  updated_ms INTEGER NOT NULL
);

-- The random salt and temporary network counters expire together.
CREATE TABLE IF NOT EXISTS windows (
  bucket INTEGER PRIMARY KEY,
  salt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS writes (
  bucket INTEGER NOT NULL,
  kind TEXT NOT NULL,
  client TEXT NOT NULL,
  hits INTEGER NOT NULL,
  PRIMARY KEY (bucket, kind, client),
  FOREIGN KEY (bucket) REFERENCES windows(bucket) ON DELETE CASCADE
);
