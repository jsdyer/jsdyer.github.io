// Public, read-only samples. Publish observations before reporting a failing run.
import {appendFileSync, existsSync, readFileSync, writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {runChecks} from '../admin/service-checks.mjs';
import {validateScheduled} from '../admin/scheduled-checks.mjs';

export function updateReport(previous, rows, checked_at, run_id) {
  if (previous !== undefined) validateScheduled(previous);
  const prior = new Map(previous?.checks.map(row => [row.id, row]));
  const changes = [];
  const checks = rows.map(row => {
    const {id, name, ok, status, detail} = row;
    const last = prior.get(id);
    const same = last?.ok === ok;
    if (ok ? last && !same : !same || last.status !== status || last.detail !== detail) {
      changes.push({id, name, at:checked_at, ok, status, detail, run_id});
    }
    return {...row, since:same ? last.since : checked_at, consecutive:same ? last.consecutive + 1 : 1,
      last_ok:ok ? checked_at : last?.last_ok ?? null,
      last_failure:ok ? last?.last_failure ?? null : checked_at};
  });
  return validateScheduled({schema:1, checked_at, run_id, ok:checks.every(row => row.ok), checks,
    events:[...changes, ...(previous?.events || [])].slice(0,100)});
}

// A first push triggers Pages and the monitor concurrently. Let the first
// scheduled or manual sample establish the directory baseline. Once present,
// a disappearing directory must fail the check on any kind of run.
export function includeExplore(previous, event) {
  return event !== 'push' || Boolean(previous?.checks?.some(row => row.id === 'explore-index'));
}

async function main(args) {
  if (args.length && (args.length !== 2 || args[0] !== '--report' || !args[1])) {
    throw Error('Usage: node scripts/check_services.mjs [--report PATH]');
  }
  const path = args[1];
  const previous = path && existsSync(path) ? JSON.parse(readFileSync(path, 'utf8')) : undefined;
  const experiences = JSON.parse(readFileSync(new URL('../data/experiences.json', import.meta.url), 'utf8'));
  const explore = includeExplore(previous, process.env.GITHUB_EVENT_NAME);
  const results = await runChecks(new AbortController().signal, fetch, {
    includeExternal:true, originSpacing:1200, experiences, includeExplore:explore,
  });
  const report = updateReport(previous, results, new Date().toISOString(), process.env.GITHUB_RUN_ID || '0');
  const summary = [
    '## CoolCode service checks', '',
    'Checked at ' + report.checked_at + '.', '',
    ...(!explore ? ['Explore directory awaits its first scheduled or manual check after deployment.', ''] : []),
    '| Service | Result | HTTP | Elapsed |',
    '| --- | --- | --- | --- |',
    ...results.map(row => `| [${row.name}](${row.url}) | ${row.detail} | ${row.status ?? '—'} | ${row.ms} ms |`), '',
  ].join('\n');
  console.log(summary);
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, summary + '\n');
  if (path) {
    writeFileSync(path, JSON.stringify(report, null, 2) + '\n');
    if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, 'report=ready\n');
  }
  if (!report.ok) process.exitCode = 1;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await main(process.argv.slice(2));
