"""Join independent observations without promoting a partial run to a full refresh."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = ('source', 'collect', 'import', 'publish', 'page', 'visitor')
ORDER = ('failed', 'review', 'unknown', 'limited', 'pass', 'na')
ESCALATION_HOURS = (24, 72, 168)


def age(now, at):
    try:
        return (now - datetime.fromisoformat(at)).total_seconds() / 3600
    except (TypeError, ValueError, OverflowError):
        return float('inf')


def recent(now, at, hours):
    return -5 / 60 <= age(now, at) <= hours


def service_samples(doc):
    """Only public, attributed sample outcomes. No request parameters or user data."""
    if not doc or doc.get('schema') != 1:
        return {}
    samples = defaultdict(list)
    for test in doc.get('checks', []):
        if test.get('tool') and isinstance(test.get('ok'), bool):
            samples[test['tool']].append(dict(id=test['id'], name=test['name'], ok=test['ok'],
                                              checked_at=doc['checked_at'], status=test['status']))
    return dict(samples)


def inspect_workflow(row, signal, previous):
    repo, flow = row['repo'], row['workflow']
    prefix = repo + '/' + flow + '/'
    ex, out = row['execution'], row['output']
    latest = ex.get('latest') or {}
    failed = latest.get('conclusion') in ('failure', 'cancelled', 'timed_out', 'action_required', 'startup_failure')
    retained = out.get('retained_areas', [])
    ports = out.get('port_coverage', {})
    partial = set(retained + ports.get('retained', []))
    unavailable = set(ports.get('unavailable', []))
    sources = {s['name'] for s in out.get('sources', []) if s['status'] != 'ok'}
    # Only explicit successful coverage can clear a prior retained-source alert.
    complete = not out.get('source_status_error') and out.get('status') not in ('unavailable', 'invalid')
    groups = [('kept', partial, 'retained_areas' in out or 'retained' in ports, 'Earlier copy'),
              ('unavailable', unavailable, 'unavailable' in ports, 'Unavailable'),
              ('source', sources, 'sources' in out, 'Source check failed')]
    for key, areas, known, label in groups:
        start = prefix + key + '/'
        for name in sorted(areas):
            signal('collect', start + name, 'failed', label + ' · ' + name)
        if known and complete:
            for old in previous:
                if old['key'].startswith(start) and old['key'][len(start):] not in areas:
                    signal('collect', old['key'], 'pass')
    if ports.get('pending'):
        signal('collect', prefix + 'pending', 'limited')
    incomplete = ex.get('collection_unconfirmed') or ex.get('step_read_error')
    reason = ' '.join(row.get('reasons', []))
    aligned = out.get('run_alignment')
    stale = out.get('status') in ('stale', 'unavailable', 'invalid')
    mixed = aligned in ('mixed', 'predates_success') or out.get('blocked_retries')
    interrupted = ex.get('error') or ex.get('state') not in (None, 'active') or ex.get('due_unobserved')
    # The partial-refresh job intentionally fails AFTER a successful deploy.
    # It reports the affected sources, not a second failure of the whole site.
    after_deploy = ex.get('passed_deploy_job') and (partial or sources)
    collection_failed = (ex.get('collection_result') == 'failure' or (failed and not after_deploy)
                         or interrupted or out.get('source_status_error') or
                         (row['status'] == 'attention' and not
                          (partial or unavailable or sources or stale or any(v.get('error') for v in row.get('counts', [])))))
    if collection_failed:
        signal('collect', prefix + 'job', 'failed', flow + ' · ' + (reason or 'Check workflow and schedule'))
    elif incomplete or (row['status'] == 'limited' and not (mixed or unavailable)):
        signal('collect', prefix + 'job', 'review', flow + ' · ' + (reason or 'Collection unconfirmed'))
    elif row['status'] == 'running' or not latest or not complete:
        signal('collect', prefix + 'job', 'unknown')
    else:
        signal('collect', prefix + 'job', 'pass' if ex.get('collection_result') == 'success' else 'limited')
    if stale or any(v.get('error') for v in row.get('counts', [])):
        signal('publish', prefix + 'receipt', 'failed', flow + ' · ' +
               ('Published check ' + out['status'] if stale else 'Published count unavailable'))
    elif mixed:
        signal('publish', prefix + 'receipt', 'review', flow + ' · Some published checks predate collection')
    elif out.get('status') == 'recent':
        signal('publish', prefix + 'receipt', 'limited' if aligned in (None, 'date_only', 'permitted_cache') else 'pass')


def assess(tools, report, now, delivery, editions, samples, previous=None):
    """One record per tool, one independent incident per failing check, regardless of display order."""
    checked = report['checked_at']
    history = previous or {}
    old = defaultdict(list)
    for entry in history.get('open', []):
        old[entry['tool']].append(entry)
    integrity = report.get('integrity', {})
    readings = {r['id']: r for r in integrity.get('tools', [])}
    workflows = defaultdict(list)
    for row in report.get('rows', []):
        for slug in row.get('tool_ids', []):
            workflows[slug].append(row)
    visits = report.get('visitor_checks') or {}
    active, resolved, results = [], [], {}
    for tool in tools:
        slug = tool['id']
        mode = tool.get('data_info', {}).get('mode')
        before = {(i['stage'], i['key']):i for i in old[slug]}
        states = defaultdict(list)

        def signal(stage, key, state, detail='', at=checked, since=None):
            states[stage].append(state)
            earlier = before.get((stage, key))
            if state in ('failed', 'review'):
                first = earlier['since'] if earlier else since if since and age(now, since) >= 0 else at
                seen = earlier['observations'] if earlier else 0
                if not earlier or age(datetime.fromisoformat(at), earlier['last']) > 0:
                    seen += 1
                active.append(dict(tool=slug, stage=stage, key=key, state=state, detail=detail[:350],
                                   since=first, last=at, observations=seen))
                before.pop((stage, key), None)
            elif earlier and state == 'pass' and age(datetime.fromisoformat(at), earlier['last']) > 0:
                resolved.append({**earlier, 'cleared': at})
                before.pop((stage, key))
        for item in editions.get(slug, []):
            at = item['checked_at']
            state = {'match':'pass', 'behind':'review', 'review':'review', 'unknown':'review'}[item['state']]
            if not recent(now, at, 26):
                state, at = 'unknown', checked
            signal('source', item['id'], state, item['label'] + ' · ' + item['detail'], at)
        for item in samples.get(slug, []):
            at = item['checked_at']
            state = ('pass' if item['ok'] else 'failed') if recent(now, at, 3) else 'unknown'
            signal('source', 'sample/' + item['id'], state, item['name'] + ' · Lookup failed', at)
        for row in workflows[slug]:
            inspect_workflow(row, signal, old[slug])
        record = readings.get(slug)
        if record is not None and integrity.get('checked_at') == checked:
            if record.get('directory'):
                signal('publish', 'catalogue', 'failed', record['directory'])
            else:
                signal('publish', 'catalogue', 'unknown' if integrity.get('directory_warning') else 'pass')
            for check in record.get('checks', []):
                if check.get('issues'):
                    signal('import', check['key'], 'failed', check['label'] + ' · ' + ' '.join(check['issues']),
                           since=check.get('since'))
                else:
                    signal('import', check['key'], 'pass' if check.get('scope') and check.get('observed') else 'limited')
        else:
            signal('publish', 'catalogue', 'unknown')
        page = delivery.get(slug)
        if page and recent(now, page['checked_at'], 30) and page['detail'] != 'No page sample within the time budget.':
            state = 'review' if page['state'] == 'unknown' else page['state']
            signal('page', 'route/' + tool['url'], state, page['detail'], page['checked_at'])
        # A page probe or browser task that predates a more recent deployment
        # remains historical evidence but cannot verify the new release.
        latest = [(r['execution'].get('latest') or {}).get('at') for r in workflows[slug]
                  if (r['execution'].get('latest') or {}).get('conclusion') == 'success'
                  or r['execution'].get('passed_deploy_job')]
        case = visits.get('cases', {}).get(slug)
        if case and recent(now, visits.get('checked_at'), 30):
            for width in ('360','1280'):
                value = case.get('screens', {}).get(width)
                state = {'pass':'pass', 'retry':'limited', 'unavailable':'unknown', None:'unknown'}.get(value, 'failed')
                signal('visitor', width + '/' + case['task'], state, str(width) + ' px · ' + str(value), visits['checked_at'])
        for stage, at in [('page', (page or {}).get('checked_at')), ('visitor', visits.get('checked_at'))]:
            if at and 'pass' in states[stage] and any(age(now, t) < age(now, at) for t in latest):
                states[stage].append('limited')
        # Missing evidence, renamed checks and cached samples never certify a recovery.
        for incident in before.values():
            if 'detail' not in incident:  # Only seed observations that were confirmed again.
                continue
            active.append({**incident, 'unconfirmed':True})
            states[incident['stage']].append('review')
        defaults = {'source':'na' if mode in ('installed','local') else 'unknown',
                    'collect':'na', 'import':'na' if mode in ('local','installed','live') else 'unknown',
                    'publish':'unknown','page':'na' if tool.get('access')=='install' else 'unknown',
                    'visitor':'na' if tool.get('access')=='install' else 'unknown'}
        results[slug] = {stage:min(states[stage], key=ORDER.index) if states[stage] else defaults[stage] for stage in STAGES}
    for incident in active:
        incident['tier'] = sum(age(now, incident['since']) >= h for h in ESCALATION_HOURS)
    active.sort(key=lambda row:(-row['tier'],row['state']!='failed',row['since'],row['tool']))
    return dict(version=1, checked_at=checked, tools=results, open=active,
                recovered=(resolved + history.get('recovered', []))[:100],
                delivery=delivery, editions=editions, samples=samples)


def report_summary(data):
    counts = Counter(r['tier'] for r in data['open'])
    impacted = len({r['tool'] for r in data['open']})
    print(f"Verification · {len(data['tools'])} tools · {impacted} need review · {counts[3]} findings open for a week")
    if path := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(path, 'a', encoding='utf-8') as f:
            print('\n## Verification from source to visitor\n', file=f)
            print(f"[Open verification maps](https://coolcode.ca/admin/#verification) · {impacted} tools to review", file=f)
            print('\n| First observed | Open findings |\n|---|---|', file=f)
            for index, label in enumerate(['Under 24 hours','1–3 days','3–7 days','7 days or longer']):
                print(f'| {label} | {counts[index]} |', file=f)


def compare_editions(previous, now, fresh=False):
    import source_editions
    saved = (previous or {}).get('editions') or {}
    if (saved and not fresh and
        {(slug, r['id']) for slug, rows in saved.items() for r in rows} == {(p.tool, p.id) for p in source_editions.PROBES}
        and all(rows and all(recent(now, row.get('checked_at'), 1 if row['state']=='unknown' else 6)
                                                 for row in rows) for rows in saved.values())):
        return saved
    return source_editions.observe(now)


def bootstrap(prior, now):
    if prior:
        return prior
    path = ROOT / 'data/operations/verification-history.json'
    if not path.is_file():
        return {}
    replay = json.loads(path.read_text())
    # Use the public archive once at rollout, never revive old incidents on a future reset.
    if not recent(now, replay['checked_at'], 48):
        return {}
    return {'open':replay['open']}


def record(tools, report, previous, page_future, edition_future, directory, now):
    services = directory / 'service-checks.json'
    samples = service_samples(json.loads(services.read_text())) if services.is_file() else {}
    history = (previous or {}).get('verification')
    data = assess(tools, report, now, page_future.result(), edition_future.result(), samples,
                  bootstrap(history, now))
    # Backfill establishes the age of a continuing problem, never a new recovery.
    if not history:
        data['recovered'] = []
        data['open'] = [r for r in data['open'] if 'detail' in r]
    report['verification'] = data
    prior = {(i['tool'],i['stage'],i['key']):i['tier'] for i in (history or {}).get('open', [])}
    for issue in data['open']:
        tier = issue['tier']
        if tier > prior.get((issue['tool'], issue['stage'], issue['key']), -1):
            # Use only catalogue IDs, fixed stages and thresholds in workflow annotations.
            level = ('first flag','24 hours','72 hours','7 days')[tier]
            print(f"::warning title=Verification ({level})::{issue['tool']} · {issue['stage']} · https://coolcode.ca/admin/?tool={issue['tool']}#verification")
    report_summary(data)
