"""Reconcile public-record joins and published download totals without additional requests."""
from datetime import date
import hashlib
import json
import math
import re
from urllib.parse import parse_qs, urlsplit


def atip(d):
    from import_checks import count, unique
    if d['keys'] != ['received', 'previous', 'closed', 'carried', 'overdue', 'onTime']:
        return False
    for fiscal, groups in d['years'].items():
        start, end = fiscal.split('-')
        if end != f'{(int(start) + 1) % 100:02}' or set(groups) != {'ati', 'privacy'}:
            return False
        for kind, sheet in groups.items():
            filename = sheet['source'].rsplit('/', 1)[-1]
            if (not sheet['source'].startswith('https://open.canada.ca/')
                    or not re.fullmatch(rf'(?:{fiscal}-{kind}-dataset|{kind}-dataset-{fiscal})(?:-1)?\.xlsx', filename)
                    or not unique(r[0] for r in sheet['rows'])):
                return False
            # The workbooks themselves contain unreconciled opening/closing amounts.
            # Check actual subsets, preserving suppressed and not-applicable cells.
            for _, received, previous, closed, carried, overdue, on_time in sheet['rows']:
                for value in (received, previous, closed, carried, overdue, on_time):
                    if value is not None:
                        count(value)
                if any(None not in pair and pair[0] > pair[1] for pair in [(overdue, carried), (on_time, closed)]):
                    return False
    return bool(d['years'])


def metric(text):
    """Re-read the displayed source cells, including Adobe duration and blank conventions."""
    text = text.strip()
    if not text or text.lower() in {'na', 'n/a', 'null', '-', '—', '--'}:
        return None, ''
    if re.fullmatch(r'\d{1,5}:\d{2}:\d{2}', text):
        hours, minutes, seconds = map(int, text.split(':'))
        return hours * 3600 + minutes * 60 + seconds, 'seconds'
    value = ''.join(text.replace(',', '').split()).replace('−', '-')
    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)%?', value):
        return None, 'text'
    return float(value.removesuffix('%')), 'percent' if value.endswith('%') else 'number'


def analytics(d):
    from import_checks import count
    from history_imports import month
    months = [month(m) for m in d['months']]
    if not months or months != sorted(set(months)):
        return False
    present = False
    for index, r in enumerate(d['series'], 1):
        raw, values, unit = r['raw'], r['values'], r['unit']
        if (count(r['id']) != index or not r['label'].strip() or len(raw) != len(months)
                or len(values) != len(months) or unit not in ('number', 'percent', 'seconds', 'text', 'mixed')):
            return False
        parsed = [metric(cell) for cell in raw]
        kinds = {kind for _, kind in parsed if kind}
        if r['label'].casefold() == 'average time spent on site' and kinds <= {'number', 'seconds'}:
            kinds = {'seconds'}
        expected_unit = next(iter(kinds)) if len(kinds) == 1 else 'mixed'
        if unit != expected_unit:
            return False
        for (source, _), value in zip(parsed, values):
            expected = None if unit in ('text', 'mixed') else source
            if value != expected or value is not None and (type(value) not in (float, int) or not math.isfinite(value)):
                return False
            present |= value is not None
    return present


def grants(d):
    from import_checks import count, unique
    groups = d['collections']
    unique(r['id'] for r in groups)
    # One reference can legitimately have several amendment rows.
    if d['method'] == 'official-csv':
        file = d['file']
        if not count(file['size']) or not re.fullmatch('[a-fA-F0-9]{32}', file['hash']) or not file['url'].startswith('https://'):
            return False
    elif d['method'] != 'datastore':
        return False
    return (count(d['source_rows']) > 0 and all(r['filters']['owner_org'] and count(r['records']) for r in groups)
            and sum(r['records'] for r in groups) == d['source_rows'])


def hansard(d):
    from import_checks import count, unique
    phrases = unique(d['phrases'])
    session, sitting, previous = (0, 0), 0, date.min
    for day, parliament, term, number, words, hits in d['rows']:
        key = (count(parliament), count(term))
        if (not all(key) or key < session or date.fromisoformat(day) < previous
                or count(number) != (sitting + 1 if key == session else 1) or not count(words)):
            return False
        session, sitting, previous = key, number, date.fromisoformat(day)
        # Phrase offset zero is valid. Several phrases may share an intervention.
        last = -1
        for offset, mentions, anchor in hits:
            if not (last < count(offset) < len(phrases) and 0 < count(mentions) <= words and count(anchor)):
                return False
            last = offset
    return bool(phrases and d['rows'])


def hearings(d):
    from import_checks import count, unique
    previous = date.fromisoformat(d['checked'])
    expected = {(code, session) for code, sessions in d['committees'].items() for session in sessions}
    found, meetings = set(), set()
    for record in d['meetings']:
        code, session = record['code'], record['session']
        key = (code, session, count(record['number']))
        day = date.fromisoformat(record['day'])
        if (not key[-1] or key in meetings or day > previous or not d['committees'][code][session].strip()):
            return False
        unique(record['topics'])
        previous = day
        found.add(key[:2])
        meetings.add(key)
    return bool(found) and found == expected


def receipts(d):
    from import_checks import count, unique
    unique(c['id'] for c in d['cases'])
    for case in d['cases']:
        hearing = date.fromisoformat(case['hearing'])
        reviewed = date.fromisoformat(case['reviewed'])
        link = case['transcript']
        ref = re.fullmatch(r'https://www\.ourcommons\.ca/DocumentViewer/en/(\d+-\d+)/([A-Z]+)/meeting-(\d+)/evidence#Int-\d+', link)
        if not ref or int(ref[3]) != count(case['meeting']) or hearing > reviewed:
            return False
        if case.get('spoken'):
            base, anchor = case['spoken'].split('#')
            if base != link.split('#')[0] or not re.fullmatch('Int-[0-9]+', anchor):
                return False
        if case.get('reply') and not hearing <= date.fromisoformat(case['reply']) <= reviewed:
            return False
        if case.get('document'):
            prefix = f"https://www.ourcommons.ca/content/Committee/{ref[1].replace('-', '')}/{ref[2]}/"
            if (not case['document'].startswith(prefix) or not count(case['page'])
                    or not case['document'].endswith('#page=' + str(case['page']))):
                return False
        elif case.get('page') is not None:
            return False
    return bool(d['cases'])


def snapshot(d):
    from import_checks import count, instant, unique
    rows = d['records']
    ids = unique(r['id'] for r in rows)
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if (not ids or instant(d['captured_at']) > instant(d['checked_at'])
            or hashlib.sha256(encoded.encode()).hexdigest() != d['records_sha256']):
        return False
    # The publisher keeps up to 300 examples, additions first. Compare the
    # complete example against its current row even if the main hash is valid.
    current = {r['id']: r for r in rows}
    changes = d['changes']
    added, changed, removed = (count(changes[k]) for k in ('added', 'changed', 'removed'))
    if (added + changed > len(ids) or changes['initial'] is not (len(ids) - added + removed == 0)
            or len(changes['examples']) != min(300, added + changed + removed)):
        return False
    seen = set()
    for i, item in enumerate(changes['examples']):
        kind = 'added' if i < added else 'changed' if i < added + changed else 'removed'
        identity = item['before' if kind == 'removed' else 'after']['id']
        if item['kind'] != kind or identity in seen:
            return False
        if kind != 'added' and item['before']['id'] != identity:
            return False
        if kind == 'changed' and item['before'] == item['after']:
            return False
        if kind == 'removed':
            if identity in ids:
                return False
        elif item['after'] != current[identity]:
            return False
        seen.add(identity)
    return True


def orders(d):
    if not snapshot(d):
        return False
    previous = None
    for r in d['records']:
        key = (date.fromisoformat(r['date']), r['id'])
        if (not re.fullmatch(r'\d{4}-\d{4}', r['id']) or r['year'] != r['date'][:4]
                or r['order'] != r['id'] or previous and previous < key):
            return False
        previous = key
        links = r['attachments']
        if r['source_url'] != (links[0] if links else 'https://orders-in-council.canada.ca/'):
            return False
        for url in links:
            dest = urlsplit(url)
            ref = parse_qs(dest.query, keep_blank_values=True).get('pc-number')
            if (dest.scheme != 'https' or dest.hostname != 'orders-in-council.canada.ca'
                    or ref is not None and ref != [r['id']]):
                return False
    return True


def sanctions(d):
    if not snapshot(d):
        return False
    for r in d['records']:
        slot = '|'.join([r['regime'], r['schedule'], r['item']])
        name = r.get('entity_or_ship') or ' '.join((r.get('given_names', '') + ' ' + r.get('surname', '')).split())
        kind = 'ship' if r.get('imo') else 'entity' if r.get('entity_or_ship') else 'individual'
        if (not r['regime'] or not r['item'] or hashlib.sha256(slot.encode()).hexdigest()[:24] != r['id']
                or name != r['name'] or kind != r['kind']
                or (r.get('listed_date', '')[:4] or 'Not reported') != r['listed_year']):
            return False
    return True


def overlaps(d):
    from import_checks import count, instant
    if d['categories'] != ['People', 'Organizations', 'Vessels', 'Aircraft', 'Other']:
        return False
    previous = date.min
    for edition in d['editions']:
        day = instant(edition['exported']).date()
        counts = edition['counts']
        total, covered = count(edition['rows']), count(edition['covered'])
        if (day <= previous or not 0 < covered <= total or covered * 10 < total * 9
                or not counts.keys() <= d['sources'].keys() or not re.fullmatch('[0-9a-f]{40}', edition['checksum'])):
            return False
        previous = day
        # The source dictionary can retain old keys. Pair indices refer to
        # this edition's own alphabetized source IDs exclusively.
        vectors = [counts[k] for k in sorted(counts)]
        if any(len(v) != 5 or not 0 < sum(map(count, v)) <= covered for v in vectors):
            return False
        memberships = sum(map(sum, vectors))
        pairs, shared = set(), 0
        incident = [0] * len(vectors)
        for i, j, *values in edition['shared']:
            if (not count(i) < count(j) < len(vectors) or (i, j) in pairs or len(values) != 5
                    or not sum(values) or any(count(n) > min(a, b) for n, a, b in zip(values, vectors[i], vectors[j]))):
                return False
            pairs.add((i, j))
            shared += sum(values)
            incident[i] += sum(values)
            incident[j] += sum(values)
        # Each covered row with k memberships contributes k-1 extra memberships,
        # k-1 incident pairs per participating source and k*(k-1)/2 pairs overall.
        if not vectors or not max(incident) <= memberships - covered <= shared:
            return False
    return bool(d['editions'])


def gazette(d):
    from import_checks import count, unique
    unique(issue['url'] for issue in d['issues'])
    # The collector expands the four latest regular indexes in each part.
    # Special issues must not displace regular ones in this window.
    detailed = set()
    for part in (1, 2):
        regular = sorted((i['date'], i['url']) for i in d['issues']
                         if i['part'] == part and i.get('extra', False) is False
                         and i['url'].endswith('/index-eng.html'))
        detailed.update(url for _, url in regular[-4:])
    parts = set()
    for issue in d['issues']:
        part, url = count(issue['part']), issue['url']
        parts.add(part)
        link = urlsplit(url)
        day = date.fromisoformat(issue['date'])
        if (link.scheme != 'https' or link.netloc not in {'gazette.gc.ca', 'www.gazette.gc.ca'}
                or not link.path.startswith(f'/rp-pr/p{part}/')):
            return False
        # Direct extras list their instruments in the annual table. Check the
        # exact set of links instead of treating them as a regular index.
        if issue.get('extra') is True:
            if not re.fullmatch(rf'/rp-pr/p{part}/{day.year}/{day}-x\d+/html/[a-z0-9_-]+-eng\.html', link.path):
                return False
            if url.endswith('/index-eng.html'):
                if 'contents' in issue:
                    return False
                continue
            expected = unique([url, *issue.get('additional_urls', [])])
            if unique(r['url'] for r in issue['contents']) != expected:
                return False
            for r in issue['contents']:
                folder, filename = r['url'].rsplit('/', 1)
                if (folder != url.rsplit('/', 1)[0] or not re.fullmatch(r'[a-z0-9_-]+-eng\.html', filename)
                        or r['kind'] != 'Extra edition' or 'comment_deadline' in r):
                    return False
            continue
        # Older captures have unmarked extras without extracted contents.
        if issue.get('extra', False) is not False:
            return False
        if 'contents' not in issue:
            if url in detailed:
                return False
            continue
        if not url.endswith('/index-eng.html') or not unique(r['url'] for r in issue['contents']):
            return False
        for r in issue['contents']:
            folder, filename = r['url'].rsplit('/', 1)
            kind = ('Published instrument' if part == 2 else
                    'Proposed regulation' if re.fullmatch(r'reg\d+-eng\.html', filename) else 'Notice or issue section')
            if folder != url.rsplit('/', 1)[0] or r['kind'] != kind:
                return False
            if 'comment_deadline' in r:
                if kind != 'Proposed regulation':
                    return False
                date.fromisoformat(r['comment_deadline'])
    return parts == {1, 2}


CHECKS = {
    'atipmetrics/data.json': ('access and privacy workbook years, institution rows and timeline counts', atip),
    'canadaanalytics/data/pulse.json': ('Canada.ca monthly cells, units and published values', analytics),
    'granttrail/data/manifest.json': ('grant collections, CSV evidence and source row total', grants),
    'hansardlines/data/history.json': ('Hansard session coverage, phrase offsets and intervention counts', hansard),
    'committeereceipt/meetings.json': ('committee names, sessions and hearing numbers', hearings),
    'committeereceipt/receipts.json': ('committee meeting links, response dates and document pages', receipts),
    'oicdiary/data/current.json': ('order identities, attachment references and change examples', orders),
    'oicdiary/data/gazette.json': ('Canada Gazette issue sections and proposed regulation deadlines', gazette),
    'sanctionsledger/data/current.json': ('sanctions regime, schedule and item identities and change examples', sanctions),
    'sanctionsledger/data/world.json': ('sanctions source memberships and shared counts by category', overlaps),
}
