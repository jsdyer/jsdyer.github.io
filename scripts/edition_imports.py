"""Reconcile published collections against the rows displayed by the tools.

Review fixed releases alongside their importer before changing reference totals.
Never request a URL supplied by a downloaded file.
"""
from collections import Counter
from datetime import date
import hashlib
import json


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def checksum(rows, multiline=False):
    if multiline:
        text = '[\n' + ',\n'.join(map(compact, rows)) + '\n]'
    else:
        text = compact(rows)
    return hashlib.sha256((text + '\n').encode()).hexdigest()


def aid(report, projects):
    from import_checks import count, unique
    sources = report['sources']
    if (unique(s['name'] for s in sources) != {
            'gac-amc-4a', 'gac-amc-4b', 'gac-amc-act_2', 'gac-amc-act_3', 'gac-amc-act_4', 'gac-amc-act_4c'}
            or sum(count(s['count']) for s in sources) != report['project_count']
            or len(unique(p['id'] for p in projects)) != count(report['project_count'])
            or checksum(projects) != report['sha256']):
        return False
    totals = {2: Counter(), 3: Counter()}
    missing = 0
    for p in projects:
        for field in ('areas', 'sectors'):
            if sum(count(weight) for code, weight in p[field]) != 10000:
                return False
        for when, kind, cents in p['tx']:
            if type(cents) is not int or type(kind) is not int:
                return False
            missing += date.fromisoformat(when) == date(1900, 1, 1)
            totals[kind].update(count=1, cents=cents, negative=int(cents < 0))
    return (dict(totals[2]) == report['commitments'] and dict(totals[3]) == report['disbursements']
            and sum(t['count'] for t in totals.values()) == count(report['transaction_count'])
            == sum(count(s['transactions']) for s in sources)
            and missing == report['undated']
            and sum(not p['partner'] for p in projects) == report['missing_partner'])


def assessments(report, projects):
    from import_checks import count, unique
    # The notice feed can lead the inventory, and several notices can relate to one assessment.
    notices = report['notices']
    for notice in notices:
        date.fromisoformat(notice['end'])
    return (len(unique(r['id'] for r in projects)) == count(report['count']) > 0
            and checksum(projects, True) == report['sha256']
            and set(report['counts']) == {'In progress', 'Completed', 'Terminated'}
            and dict(Counter(r['status'] for r in projects)) == report['counts']
            and sum(not p['place'] for p in projects) == report['missing_place']
            and max(p['updated'] for p in projects) == report['latest_update']
            and all(date.fromisoformat(p['start']) <= date.fromisoformat(p['updated']) for p in projects)
            and len(unique(n['document'] for n in notices)) == count(report['notice_count']))


def disasters(report, events):
    from import_checks import unique
    starts = [date.fromisoformat(e['start']) for e in events]
    return (len(unique(e['id'] for e in events)) == report['count'] == 1048
            and checksum(events, True) == report['outputHash']
            and report['sourceRows'] == len(events) + sum(report['excluded'].values()) + len(report['continuations']) == 1490
            and report['continuations'] == [1038]
            and min(starts).isoformat() == report['firstStart'] == '1900-09-11'
            and max(starts).isoformat() == report['lastStart'] == '2022-12-22'
            and [e['id'] for e in events if e['end'] is None] == report['withheldEnds'] == [1384]
            and all(e['provinces'] and (e['end'] is None or date.fromisoformat(e['end']) >= start)
                    for e, start in zip(events, starts)))


def laboratory(report, ledger):
    # Compare decoded values too. Reordering a lookup table can change every
    # row while leaving all integer references within bounds.
    if (any(ledger[k] != v for k, v in report.items()) or len(ledger['values']) != len(report['fields'])
            or len(report['fields']) != 19 or len(ledger['rows']) != report['rowCount'] or report['rowCount'] != 20486
            or [s['id'] for s in report['sources']] != ['dairy','eggs','seafood','meat','processed','fresh']):
        return False
    i = 0
    for source in report['sources']:
        rows = []
        for r in ledger['rows'][i:i+source['rowCount']]:
            if len(r) != 19 or any(type(n) is not int or n < 0 for n in r):
                return False
            rows.append(tuple(column[j] for column, j in zip(ledger['values'], r)))
        if (len(rows) != source['rowCount'] or len(set(rows)) != source['distinctRows']
                or hashlib.sha256(compact(sorted(rows)).encode()).hexdigest() != source['contentSha256']):
            return False
        i += len(rows)
    return i == len(ledger['rows'])


def survey(d):
    results = Counter()
    if (d['years'] != ['2019','2020','2022','2024'] or len(d['questions']) != 112
            or len(d['departments']) != 94 or d['departments'].keys() != d['series'].keys()
            or d['departments']['00-0'] != 'Public Service'):
        return False
    for group in d['series'].values():
        if group.keys() != d['questions'].keys():
            return False
        for series in group.values():
            if len(series) != 4:
                return False
            for year, point in zip(d['years'], series):
                if point in (None, 'X', 'blank', 'unscored'):
                    continue
                pct, respondents = point
                if type(pct) is not int or not 0 <= pct <= 100 or type(respondents) is not int or respondents < 1:
                    return False
                results[year] += 1
    return (list(map(results.get, d['years'])) == [5100, 6016, 7132, 10383]
            and d['series']['01-0']['Q07'][-1][0] == 70 and d['series']['00-0']['Q07'][-1][0] == 69)


TICKETS = (2868448, 2774553, 2760045, 2805492, 2746154, 2613156, 2484983, 2168493, 2254761,
           2144226, 2044288, 2213939, 1403663, 1481709, 1821887, 2256360, 2147159, 2051175)


def parking(d):
    from import_checks import count, unique
    years = d['years']
    unique(y['sha256'] for y in years)
    if len(years) != len(TICKETS) or d['count'] != sum(TICKETS):
        return False
    for index, (y, expected) in enumerate(zip(years, TICKETS)):
        unique((g['code'], g['label']) for g in y['groups'])
        if (y['year'] != 2008 + index or y['rows'] != expected
                or sum(map(count, y['files'].values())) != expected):
            return False
        rows = unknown = 0
        for group in y['groups']:
            hours = group['hours']
            months = group['months']
            if len(months) != 12 or len(hours) != 25:
                return False
            n = sum(map(count, hours))
            if n != sum(count(v) for m in months for v in m.values()):
                return False
            rows += n
            unknown += hours[-1]
        if rows != expected or unknown != y['unknownHour']:
            return False
    return sum(y['unknownHour'] for y in years) == 27631 and sum(y['addressQuotes'] for y in years) == 6


CHECKS = {
    'parkingledger/data/ledger.json': ('annual Toronto ticket totals, infraction groups, fines and missing hours', parking),
    'publicservicepulse/survey-2024.json': ('survey questions, organizations, waves and positive responses', survey),
}

COMPANIONS = {
    'aidatlas/data/manifest.json': ('aidatlas/data/projects.json', 'aid IDs, allocation shares and signed transaction totals', aid),
    'disasterdiary/data-status.json': ('disasterdiary/data/events.json', 'disaster dates, exclusions and workbook totals', disasters),
    'foodlabledger/edition.json': ('foodlabledger/ledger.json', 'decoded lab results against each reviewed commodity file', laboratory),
    'projectimpact/data/index.json': ('projectimpact/data/projects.json', 'assessment identities, status totals and notice IDs', assessments),
}
