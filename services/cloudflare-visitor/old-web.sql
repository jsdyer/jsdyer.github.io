-- Run once on the reports D1 database before deploying the visitor Worker.
-- Each row contains a single aggregate. Neither places nor years are joined.
CREATE TABLE IF NOT EXISTS old_web_daily (
  day TEXT NOT NULL,
  experience TEXT NOT NULL CHECK(experience IN ('explorer','canada','evening')),
  dimension TEXT NOT NULL CHECK(dimension IN ('open','year','city')),
  value TEXT NOT NULL,
  total INTEGER NOT NULL CHECK(total > 0),
  PRIMARY KEY(day,experience,dimension,value)
) WITHOUT ROWID;
