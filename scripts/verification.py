"""Join independent observations without promoting a partial run to a full refresh."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = ('source', 'collect', 'import', 'publish', 'page', 'render', 'visitor')
ORDER = ('failed', 'review', 'unknown', 'limited', 'pass', 'na')
ESCALATION_HOURS = (24, 72, 168)

# Only reviewed descriptions of the same exercise may retire an old incident.
# A passing check of a different task on the same tool is insufficient.
VISITOR_PREDECESSORS = {
    ('eclipseatlas', 'Find Halifax NS by province abbreviation and verify the Sun’s covered area at the April 2024 eclipse peak.'):
        'Find Halifax NS by province abbreviation and verify local coverage at the April 2024 eclipse peak.',
}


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


def inspect_workflow(row, signal, previous, now):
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
        # A later verified scheduled run can close a workflow failure even
        # when there is no separate download step. Keep that limitation visible.
        refresh = latest if row['status'] == 'workflow_only' else (ex.get('latest_refresh') or {})
        workflow_ok = (row['status'] in ('checked', 'workflow_only') and refresh.get('conclusion') == 'success'
                       and not ex.get('collection_result') and refresh.get('at'))
        signal('collect', prefix + 'job', 'pass' if ex.get('collection_result') == 'success' else 'limited',
               confirmed_at=workflow_ok)
    if stale or any(v.get('error') for v in row.get('counts', [])):
        signal('publish', prefix + 'receipt', 'failed', flow + ' · ' +
               ('Published check ' + out['status'] if stale else 'Published count unavailable'))
    elif mixed:
        signal('publish', prefix + 'receipt', 'review', flow + ' · Some published checks predate collection')
    elif out.get('status') == 'recent':
        checks = out.get('checks', [])
        verified = (checks and all(c.get('timestamp') and c.get('status') == 'fresh' for c in checks)
                    and max((c['timestamp'] for c in checks), key=lambda t: age(now, t)))
        signal('publish', prefix + 'receipt', 'limited' if aligned in (None, 'date_only', 'permitted_cache') else 'pass',
               confirmed_at=verified)


def provider_checks(receipts):
    """Retain individual credential evidence but count one incident per provider product."""
    groups=defaultdict(list)
    for row in receipts or ():
        groups[(row['tool'],row['label'],row['host'])].append(row)
    for group in groups.values():
        if len(group)==1:
            yield group[0]
            continue
        worst=min(group,key=lambda r:(ORDER.index(r['state']),
                     r['status']!='missing',r.get('blocked')!='missing',r.get('blocked')!='rejected'))
        missing=[r['key'] for r in group if r['status']=='missing']
        keys=' + '.join(r['key'] for r in group)
        if missing:
            detail='Missing '+', '.join(missing)+'. Check the '+('repository' if worst['host']=='github' else 'Worker')+' secrets.'
        elif worst['status']=='rejected':
            detail='Access refused for the pair. Check both credentials and the product subscription.'
        else:
            detail=worst['detail']
        yield dict(worst,key=keys,detail=detail)


def assess(tools, report, now, delivery, editions, samples, previous=None, renders=None, credentials=None):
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
    renders = renders or {}
    active, resolved, results = [], [], {}
    checks=list(provider_checks(credentials))
    for tool in tools:
        slug = tool['id']
        mode = tool.get('data_info', {}).get('mode')
        before = {(i['stage'], i['key']):i for i in old[slug]}
        states = defaultdict(list)

        def signal(stage, key, state, detail='', at=checked, since=None, confirmed_at=None):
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
            elif (earlier and age(datetime.fromisoformat(at), earlier['last']) > 0 and
                  (state == 'pass' or (state == 'limited' and confirmed_at and
                   0 <= age(now, confirmed_at) < age(now, earlier['last'])))):
                resolved.append({**earlier, 'cleared': at})
                before.pop((stage, key))
        for receipt in checks:
            if receipt['tool'] == slug:
                signal('source', 'api/'+receipt['key'], receipt['state'],
                       receipt['label']+' · '+receipt['key']+' · '+receipt['detail'])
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
            inspect_workflow(row, signal, old[slug], now)
        record = readings.get(slug)
        if record is not None and integrity.get('checked_at') == checked:
            if record.get('directory'):
                signal('publish', 'catalogue', 'failed', record['directory'])
            else:
                signal('publish', 'catalogue', 'unknown' if integrity.get('directory_warning') else 'pass')
                if not any(row['output'].get('status') in ('recent','stale','unavailable','invalid')
                           for row in workflows[slug]):
                    states['publish'].append('limited')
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
        case = visits.get('cases', {}).get(slug) or {}
        render = renders.get(slug) or {}
        for stage, item, at, key in [('visitor', case, visits.get('checked_at'), case.get('task')),
                                      ('render', render, render.get('checked_at'), tool['url'])]:
            if not item or not recent(now, at, 30):
                continue
            for width in ('360', '1280'):
                value = item.get('screens', {}).get(width)
                state = {'pass':'pass', 'retry':'limited', 'unavailable':'unknown', None:'unknown'}.get(value, 'failed')
                signal(stage, width + '/' + key, state, width + ' px · ' + str(value), at)
                if stage == 'visitor' and state == 'pass':
                    earlier = VISITOR_PREDECESSORS.get((slug, key))
                    if earlier and (stage, width + '/' + earlier) in before:
                        signal(stage, width + '/' + earlier, 'pass', at=at)
        for stage, at in [('page', (page or {}).get('checked_at')), ('render', render.get('checked_at')),
                          ('visitor', visits.get('checked_at'))]:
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
                    'render':'na' if tool.get('access')=='install' or tool.get('hosting')=='external' else 'unknown',
                    'visitor':'na' if tool.get('access')=='install' else 'unknown'}
        results[slug] = {stage:min(states[stage], key=ORDER.index) if states[stage] else defaults[stage] for stage in STAGES}
    for incident in active:
        incident['tier'] = sum(age(now, incident['since']) >= h for h in ESCALATION_HOURS)
    active.sort(key=lambda row:(-row['tier'],row['state']!='failed',row['since'],row['tool']))
    return dict(version=1, checked_at=checked, tools=results, open=active,
                recovered=(resolved + history.get('recovered', []))[:100],
                delivery=delivery, editions=editions, samples=samples, renders=renders, credentials=credentials or [])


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
        {(slug, r['id'], r.get('url')) for slug, rows in saved.items() for r in rows} ==
        {(p.tool, p.id, source_editions.table(p.id.removeprefix('statcan-')) if p.frequency else p.official)
         for p in source_editions.PROBES}
        and all(rows and all(recent(now, row.get('checked_at'), 6 if row['state']=='match' else 1)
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


def record(tools, report, previous, page_future, edition_future, directory, now, renders=None, credentials=None):
    services = directory / 'service-checks.json'
    samples = service_samples(json.loads(services.read_text())) if services.is_file() else {}
    history = (previous or {}).get('verification')
    data = assess(tools, report, now, page_future.result(), edition_future.result(), samples,
                  bootstrap(history, now), renders, credentials)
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
    for check in provider_checks(data['credentials']):
        if check['state']=='failed':
            print(f"::error title=API check failed::{check['key']} · {check['blocked'] or check['status']} · https://coolcode.ca/admin/#api-keys")
    report_summary(data)
