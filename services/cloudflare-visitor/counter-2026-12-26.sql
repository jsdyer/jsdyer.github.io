-- Additive, one-time upgrade of the existing reporting database, before
-- deploying readers. Never move historical values into the new columns.
-- A zero screened count means an older or unscreened raw row. A zero
-- known count means the browser gave us no usable navigation information.
ALTER TABLE counts ADD COLUMN screened INTEGER NOT NULL DEFAULT 0;
ALTER TABLE counts ADD COLUMN included INTEGER NOT NULL DEFAULT 0;
ALTER TABLE counts ADD COLUMN known INTEGER NOT NULL DEFAULT 0;
ALTER TABLE counts ADD COLUMN opened INTEGER NOT NULL DEFAULT 0;
ALTER TABLE counts ADD COLUMN refreshed INTEGER NOT NULL DEFAULT 0;
ALTER TABLE count_minutes ADD COLUMN screened INTEGER NOT NULL DEFAULT 0;
ALTER TABLE count_minutes ADD COLUMN included INTEGER NOT NULL DEFAULT 0;
ALTER TABLE count_minutes ADD COLUMN known INTEGER NOT NULL DEFAULT 0;
ALTER TABLE count_minutes ADD COLUMN opened INTEGER NOT NULL DEFAULT 0;
ALTER TABLE count_minutes ADD COLUMN refreshed INTEGER NOT NULL DEFAULT 0;

-- Live writes increment only one side of each UNION. All pre-existing
-- minute and day totals, including incomplete coverage, remain as recorded.
CREATE VIEW traffic_screened_days AS
  SELECT day,tool,experiment,measured,total FROM screened_days
  UNION ALL SELECT day,tool,experiment,screened,included FROM counts
  WHERE type='pageview' AND screened>0;
CREATE VIEW traffic_screened_minutes AS
  SELECT minute,tool,experiment,measured,total FROM screened_minutes
  UNION ALL SELECT minute,tool,experiment,screened,included FROM count_minutes
  WHERE type='pageview' AND screened>0;
CREATE VIEW traffic_open_days AS
  SELECT day,tool,experiment,measured,total,flagged,reloads FROM open_days
  UNION ALL SELECT day,tool,experiment,known,opened,known-opened-refreshed,refreshed FROM counts
  WHERE type='pageview' AND known>0;
CREATE VIEW traffic_open_minutes AS
  SELECT minute,tool,experiment,measured,total,flagged,reloads FROM open_minutes
  UNION ALL SELECT minute,tool,experiment,known,opened,known-opened-refreshed,refreshed FROM count_minutes
  WHERE type='pageview' AND known>0;

-- A clear page with unknown navigation is not a reload. Only record actual
-- reloads in each independent dimension. No historical reclassification.
ALTER TABLE agent_days ADD COLUMN reloads INTEGER NOT NULL DEFAULT 0;
ALTER TABLE agent_minutes ADD COLUMN reloads INTEGER NOT NULL DEFAULT 0;
ALTER TABLE region_days ADD COLUMN reloads INTEGER NOT NULL DEFAULT 0;
ALTER TABLE region_minutes ADD COLUMN reloads INTEGER NOT NULL DEFAULT 0;
ALTER TABLE asn_days ADD COLUMN reloads INTEGER NOT NULL DEFAULT 0;
