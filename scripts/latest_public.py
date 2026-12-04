"""Dated public developments. Collection clocks never substitute for publication dates."""
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from html import unescape
import re
from urllib.parse import quote, urlencode, urlsplit


def clean(value):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', value or '')).split())


def short(value, limit=100):
    text = clean(value)
    return text if len(text) <= limit else text[:limit-1].rsplit(' ', 1)[0].rstrip(' ,.-') + '…'


def sentence(value):
    return value if value.endswith(('.', '?', '!', '…')) else value + '.'


def instant(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (AttributeError, ValueError):
        return None


def day(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        dt = instant(value)
        return dt.date().isoformat() if dt else None


def grouped(rows, field):
    groups = defaultdict(list)
    for row in rows:
        stamp = day(row.get(field))
        if stamp:
            groups[stamp].append(row)
    return sorted(groups.items(), reverse=True)


def story(key, when, kind, title, detail, url, source, publisher, weight):
    return dict(key=key, when=when, kind=kind, title=short(title, 108),
                detail=sentence(short(detail, 255)), url=url, source=source,
                publisher=publisher, weight=weight)


def plural(n, noun):
    return f'{n:,} {noun}' + ('' if n == 1 else 's')


def canadian_notices(fetch):
    rows = fetch('exploitgraveyard/data/canada.json')['notices']
    for stamp, group in grouped(rows, 'updated'):
        # One update digest per date. The KEV intersection is edition-specific.
        lead = max(group, key=lambda r: (len(r['matched']), r['type'] == 'Alert', len(r['cves']), r['serial']))
        cited = {c for r in group for c in r['cves']}
        listed = {c for r in group for c in r['matched']}
        title = re.sub(r'\s*\('+re.escape(lead['serial'])+r'\)', '', lead['title'])
        others = [short(re.split(r'\s+security (?:advisory|alert)', r['title'], flags=re.I)[0],32)
                  for r in group if r['serial']!=lead['serial']]
        detail = f"Canada’s Cyber Centre updated {lead['serial']}"
        if len(group)>1:
            detail += f" and {plural(len(group)-1,'other notice')}"
            if others:
                detail += ', including notices on '+' and '.join(dict.fromkeys(others[:2]))
        detail += '.'
        if cited:
            detail += f" The US known-exploited catalogue includes {len(listed):,} of the {len(cited):,} distinct CVE identifiers cited across these updates."
        if len(group)>1 and ' security advisory' in title.lower():
            name = re.split(r'\s+security advisory', title, flags=re.I)[0]
            title = f"Cyber Centre updates {len(group):,} notices including an advisory on {name}"
        yield story('notices-'+stamp, stamp, 'Notice updated', title, detail,
                    '/exploitgraveyard/?ca='+quote(lead['serial'], safe=''),
                    'https://www.cyber.gc.ca'+lead['path'], 'Canadian Cyber Centre',
                    4 if listed or lead['type']=='Alert' else 2)


def vulnerabilities(fetch):
    rows = fetch('patchsignal/kev.json')['rows']
    for stamp, group in grouped(rows, 'added'):
        vendors = Counter(r['vendor'] for r in group)
        lead = max(group, key=lambda r: (r.get('ransomware')=='Known', vendors[r['vendor']], r['id']))
        product = lead['product']
        if not product.casefold().startswith(lead['vendor'].casefold()):
            product = lead['vendor']+' '+product
        n = len(group)
        title = f"CISA lists a known exploited flaw in {short(product, 60)}"
        issue = clean(lead.get('name'))
        for prefix in (lead['vendor'],lead['product']):
            issue = re.sub('^'+re.escape(prefix)+r'\s+', '', issue, flags=re.I)
        detail = sentence('CISA describes '+lead['id']+' as “'+issue+'”' if issue else lead['id']+' entered the US catalogue')
        if n>1:
            detail += f" CISA added {n:,} vulnerabilities across {plural(len(vendors),'vendor')} that day."
        if lead.get('ransomware')=='Known' and n==1:
            detail += " CISA reports use of this vulnerability in ransomware campaigns."
        yield story('kev-'+stamp, stamp, 'Catalogue addition', title, detail,
                    '/patchsignal/#cve='+quote(lead['id'], safe=''),
                    'https://www.cisa.gov/known-exploited-vulnerabilities-catalog?search_api_fulltext='+quote(lead['id'], safe=''),
                    'US CISA', 4 if lead.get('ransomware')=='Known' or n>=5 else 3)


def privacy(fetch):
    rows = fetch('pipeda-findings/data/index.json')['records']
    dates = defaultdict(list)
    for row in rows:
        published = day(row.get('published'))
        if published:
            dates[row['kind']].append(published)
    for values in dates.values():
        values.sort()
    for stamp, group in grouped(rows, 'published'):
        # A joint finding and its overview can share a report number.
        seen = set()
        for r in sorted(group,key=lambda x:(x['title'].lower().startswith('overview'),x['url'])):
            key = urlsplit(r['url']).path.strip('/')
            identity = r.get('id') or key
            if identity in seen:
                continue
            seen.add(identity)
            title = clean(r['title'])
            match = re.match(r'Compliance Letter .*?\bby (.+)', title, re.I)
            if match:
                org = re.split(r'\s*\([“"]', match[1])[0]
                title = 'Privacy Commissioner publishes a compliance letter from '+org
            terms = r.get('id') or (org if match else r['title'])
            query = urlencode({'q':terms, 'period':stamp[:4]})
            detail = f"The federal privacy office published this {r['kind'].lower()}"
            if r.get('id'):
                detail += ' under report '+r['id']
            detail += '.'
            if r.get('findingDate') and r['findingDate'] != stamp:
                detail += ' The findings are dated '+r['findingDate']+'.'
            elif match:
                previous = bisect_left(dates[r['kind']],stamp)
                if previous:
                    prior = dates[r['kind']][previous-1]
                    gap = (date.fromisoformat(stamp)-date.fromisoformat(prior)).days
                    detail = f"The previous compliance letter in this public catalogue appeared {plural(gap,'day')} earlier, on {prior}."
                else:
                    detail = 'This is the earliest compliance letter in the public catalogue.'
            yield story(key, stamp, 'Privacy publication', title, detail,
                        '/pipeda-findings/?'+query, r['url'], 'Privacy Commissioner of Canada', 4)
            if len(seen)==2:
                break


def cabinet(fetch):
    data = fetch('oicdiary/data/current.json')
    for stamp, group in grouped(data['records'], 'date'):
        # Prefer substantive regulatory changes over repeated routine appointments.
        def rank(r):
            title = r['title'].lower()
            return (not title.startswith(('appointment','reappointment','designation')),
                    any(w in title for w in ('amend','regulation','coming into force')),
                    bool(r.get('summary')),r['order'])
        lead = max(group,key=rank)
        title = clean(lead['title'])
        summary = clean(lead.get('summary'))
        if summary.lower().startswith(title.lower()+' in order to '):
            title += ' to '+summary[len(title+' in order to '):]
            summary = ''
        detail = f"Cabinet approved P.C. {lead['order']}"
        if len(group)>1:
            detail += f", one of {len(group):,} orders in this collection approved that day"
        detail += '.'
        if summary and summary.casefold()!=title.casefold():
            detail += ' '+summary
        elif lead.get('statute') and lead['statute'] not in title:
            detail += ' The listed authority is the '+lead['statute']+'.'
        query = urlencode({'at':data['captured_at'],'order':lead['order']})
        yield story(lead['order'], stamp, 'Order approved', title, detail, '/oicdiary/#'+query,
                    lead['source_url'], 'Privy Council Office', 4 if all(rank(lead)[:2]) else 2)


def incidents(fetch):
    entry = fetch('statusledger/data/index.json')['captures'][0]
    if not re.fullmatch(r'\d{8}T\d{6}Z\.json',entry['file']):
        raise ValueError('Unexpected status capture path')
    data = fetch('statusledger/data/'+entry['file'])
    candidates = []
    for provider in data['providers']:
        for event in provider['events']:
            if event['kind']!='incident' or not event.get('url'):
                continue
            start = instant(event.get('started_at') or event.get('created_at'))
            end = instant(event.get('resolved_at'))
            if not start or (end and end<start):
                continue
            when = (end or start).isoformat()
            impact = event.get('impact','none')
            weight = {'critical':5,'major':4,'minor':2}.get(impact,1)
            components = ', '.join(c['name'] for c in event.get('components',[])[:3])
            detail = f"{provider['name']} reported {impact} impact" if impact in ('critical','major','minor') else f"{provider['name']} logged an incident"
            if components:
                detail += ' affecting '+components
            detail += '.'
            if end:
                minutes = round((end-start).total_seconds()/60)
                length = (f'{minutes//60} h {minutes%60} min' if minutes>=60 else
                          f'{minutes} min' if minutes else 'less than one minute')
                detail += f" Its recorded start and resolution were {length} apart."
                if minutes>=120:
                    weight=min(5,weight+1)
            key = f"{provider['id']}:incident:{event['id']}"
            query = urlencode({'capture':data['captured_at'],'report':key})
            candidates.append(story(key,when,'Incident resolved' if end else 'Incident reported',
                                    provider['name']+' · '+event['name'],detail,
                                    '/statusledger/?'+query+'#detail',event['url'],provider['name'],weight))
    for _, group in grouped(candidates,'when'):
        yield from sorted(group,key=lambda r:(r['weight'],r['when']),reverse=True)[:2]


def tender_source(row):
    return 'https://canadabuys.canada.ca/en/tender-opportunities?'+urlencode({'words':row.get('sol') or row['ref']})


def tender_url(row):
    return '/bidwindow/?'+urlencode({'ref':row['ref']})+'#matches'


def closing(value):
    # CanadaBuys exports wall-clock closing times at a fixed UTC−05:00.
    try:
        return datetime.strptime(value,'%Y-%m-%dT%H:%M:%S')
    except (TypeError,ValueError):
        return None


def tenders(fetch):
    data = fetch('bidwindow/data/notices.json')
    rows = data['notices']
    for stamp, group in grouped(rows,'published'):
        eligible = [r for r in group if r.get('ref') and (r.get('title') or r.get('fr'))]
        if not eligible:
            continue
        def rank(r):
            title = clean(r.get('title') or r.get('fr'))
            return (bool(re.search(r'\b(?:telecommunications?|broadband|fibre|remediation|cybersecurity|satellite|transit|housing)\b',title,re.I)),
                    bool(r.get('buyer')),bool(closing(r.get('closed'))),-len(title),r['ref'])
        lead = max(eligible,key=rank)
        buyer = short(lead.get('buyer'),75) or 'The buyer'
        detail = f"{buyer} listed this opportunity"
        if len(eligible)>1:
            detail += f" among {len(eligible):,} notices in the open file with this publication date"
        detail += '.'
        close = closing(lead.get('closed'))
        if close:
            detail += f" The file gives a closing time of {close:%Y-%m-%d %H:%M} UTC−05:00."
        yield story('published-'+stamp,stamp,'Tender published',lead.get('title') or lead['fr'],
                    detail,tender_url(lead),tender_source(lead),'CanadaBuys',3 if rank(lead)[0] else 2)

    # This is the first observation of a changed file, never a routine recheck.
    observed = instant(data.get('changes_observed_at'))
    previous = instant(data.get('previous_source_modified_at'))
    if not observed or not previous or previous >= observed:
        return
    moves = []
    for row in rows:
        old,new = closing(row.get('previous_close')),closing(row.get('closed'))
        if old and new and old!=new and row.get('ref'):
            moves.append((row,old,new))
    if not moves:
        return
    earlier = sum(new<old for _,old,new in moves)
    lead,old,new = max(moves,key=lambda m:(m[2]<m[1],abs(m[2]-m[1]),m[0]['ref']))
    title = f"CanadaBuys shows {plural(len(moves),'changed deadline')}"
    if earlier:
        title += f", with {earlier} brought forward"
    example = short(lead.get('title') or lead.get('fr') or lead['ref'],85)
    detail = (f"Compared with the {previous:%Y-%m-%d} file, {len(moves)-earlier} moved later. "
              f"“{example}” moved from {old:%Y-%m-%d %H:%M} to {new:%Y-%m-%d %H:%M} UTC−05:00.")
    yield story('changes-'+observed.strftime('%Y%m%dT%H%M%SZ'),observed.isoformat(),
                'Deadline changes observed',title,detail,tender_url(lead),tender_source(lead),
                'CanadaBuys',4 if earlier else 3)


SOURCES = {
    'exploitgraveyard': canadian_notices,
    'patchsignal': vulnerabilities,
    'pipeda-findings': privacy,
    'oicdiary': cabinet,
    'statusledger': incidents,
    'bidwindow': tenders,
}
