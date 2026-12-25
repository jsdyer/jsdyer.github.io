// Upgrade the same pre-existing tables as production. New diagnostics
// tables created by the Worker already include the reload column.
import {readFileSync} from 'node:fs';
const migration=readFileSync(new URL('../services/cloudflare-visitor/counter-2026-12-26.sql',import.meta.url),'utf8');
export function upgradeTraffic(sql) {
  sql.exec(`CREATE TABLE count_minutes(minute INTEGER NOT NULL,tool TEXT NOT NULL,experiment TEXT NOT NULL,
    variant TEXT NOT NULL,type TEXT NOT NULL,total INTEGER NOT NULL,
    PRIMARY KEY(minute,tool,experiment,variant,type)) WITHOUT ROWID`);
  for(const time of ['day','minute']){
    for(const series of ['screened','open']){
      sql.exec(`CREATE TABLE ${series}_${time}s(${time} ${time==='day'?'TEXT':'INTEGER'} NOT NULL,
        tool TEXT NOT NULL, experiment TEXT NOT NULL, measured INTEGER NOT NULL, total INTEGER NOT NULL,
        ${series==='open'?'flagged INTEGER NOT NULL,reloads INTEGER NOT NULL,':''}
        PRIMARY KEY(${time},tool,experiment)) WITHOUT ROWID`);
    }
  }
  sql.exec(migration.split('ALTER TABLE agent_days')[0]);
}
