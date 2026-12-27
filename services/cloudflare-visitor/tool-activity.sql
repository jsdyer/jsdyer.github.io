-- Apply once to the existing reporting DB. Only fixed public keys and counts.
CREATE TABLE IF NOT EXISTS tool_activity_daily (
  day TEXT NOT NULL,
  tool TEXT NOT NULL,
  dimension TEXT NOT NULL CHECK (dimension IN ('open','use','feature','choice')),
  feature TEXT NOT NULL DEFAULT '',
  value TEXT NOT NULL DEFAULT '',
  total INTEGER NOT NULL CHECK(total>0),
  PRIMARY KEY(day,tool,dimension,feature,value)
) WITHOUT ROWID;
