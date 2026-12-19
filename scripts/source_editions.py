"""Compare named publisher editions with the editions a CoolCode visitor gets.

An edition match is deliberately narrow. A publisher may revise rows without
changing the period or the file name. This check neither imports rows nor resets
the collector's clock. Add a pair of fixed public URLs and strict readers below.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import partial
from html.parser import HTMLParser
from http.client import HTTPException
import io
import re
from time import monotonic
from typing import Callable
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from refresh_dates import parse_metadata, select

SITE = 'https://coolcode.ca/'
CGA = 'https://www.cga.cw/en/133i348441001'
REGISTER = SITE + 'gamblingregulatorwatch/regulators/cga/'
PDF = 'https://gamingcontrol.spin-cdn.com/media/license_registry/'
STAT = 'https://www150.statcan.gc.ca/t1/tbl1/en/'
WDS = 'https://www150.statcan.gc.ca/t1/wds/rest/getAllCubesListLite'
WDS_LIMIT = 8 * 1024 * 1024  # One catalogue of all tables, currently about 5 MB.
AB = 'e4ecb4fa-28b5-4abb-8c32-b2a76d2a6ee0'
SSC = '62f76982-ee86-43f5-90d5-146d9eeeded1'
SSC_CSV = '63ad98ed-d163-4834-a532-29307e99da24'
LIMIT = 512 * 1024
TIMEOUT = 9
BUDGET = 24


@dataclass(frozen=True)
class Probe:
    tool: str
    id: str
    label: str
    official: str
    upstream: Callable[[str], str]
    live: str
    saved: Callable[[str], str]
    scope: str
    frequency: str = ''


def require(condition):
    if not condition:
        raise ValueError('Unrecognized edition')


def month(value):
    require(re.fullmatch(r'20[0-9]{2}-(0[1-9]|1[0-2])', value))
    return value


def one(values):
    result, = set(values)
    return result


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.items = []
        self.href = None
        self.feed(html)
        self.close()
        require('</html>' in html.lower())

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = dict(attrs).get('href')
            self.parts = []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.href:
            self.items.append((self.href, ' '.join(''.join(self.parts).lower().split())))
            self.href = None


def cga(html, *, kind, live=False):
    """Compare the two document links separately. Never use the certificate date."""
    names = {'ogl_registry': 'online gaming licenses', 'enforcement_register': 'enforcement register'}
    links = Links(html).items
    if live:
        # The profile also has a top-level 'Official register' link to the index.
        url = one(u.split('#')[0] for u, _ in links if u.startswith(PDF) and kind in u)
    else:
        url = one(u for u, label in links if label == names[kind])
    match = re.fullmatch(re.escape(PDF) + r'(20[0-9]{6})_\1_' + kind + r'\.pdf', url)
    require(match)
    edition = datetime.strptime(match[1], '%Y%m%d').date().isoformat()
    if live and kind == 'ogl_registry':
        require(one(re.findall(r'Register dated ([0-9-]+)', html)) == edition)
    return edition


def resources(text, package):
    doc = parse_metadata(text)
    require(doc['success'] is True and doc['result']['id'] == package)
    return [r for r in doc['result']['resources'] if r['state'] == 'active']


def alberta(text):
    # The latest *quarter* matters. A revision to an earlier file can be newer.
    periods = []
    for row in resources(text, AB):
        if row['format'] in ('PDF', 'HTML'):
            continue
        require(row['format'] == 'CSV' and row['url'].startswith(f'https://open.alberta.ca/dataset/{AB}/resource/'))
        match = re.fullmatch(r'Child Care Information\s*[-–]\s*(\w+ [0-9]{4})', row['name'], re.I)
        require(match)
        period = datetime.strptime(match[1], '%B %Y')
        require(period.month in (3, 6, 9, 12))
        require(row['url'].endswith(period.strftime('/download/child-care-open-data-%Y%m.csv')))
        periods.append(period.strftime('%Y-%m'))
    return max(periods)


def archive(text):
    return max(month(item['month']) for item in parse_metadata(text)['editions'])


def incidents(text):
    row, = [r for r in resources(text, SSC) if 'en' in r['language'] and r['format'] == 'CSV']
    base = f'https://open.canada.ca/data/dataset/{SSC}/resource/{SSC_CSV}/download/'
    match = re.fullmatch(re.escape(base) + r'critical-incident-report-en-([a-z]+-20[0-9]{2})\.csv', row['url'])
    require(row['id'] == SSC_CSV and match)
    return datetime.strptime(match[1], '%B-%Y').strftime('%Y-%m')


def incident_links(html):
    # The downloadable CSV and data used by the interactive tool must agree.
    links = Links(html).items
    months = [one(month(m[1]) for u, _ in links
                  if (m := re.fullmatch(r'\.\./editions/ssc-([0-9-]+)\.' + ext, u)))
              for ext in ('csv', 'json')]
    return one(months)


def table(pid):
    return STAT + f'tv.action?pid={pid}01'


def statcan(text, *, pid, frequency):
    rows = csv.reader(io.StringIO(text), strict=True)
    columns = next(rows)
    require(len(set(columns)) == len(columns))
    row = dict(zip(columns, next(rows)))
    require(row['Product Id'] == pid and row['URL'] == table(pid)
            and row['Frequency'] == frequency and row['Archive Status'].startswith('CURRENT -'))
    through = date.fromisoformat(row['End Reference Period'])
    require(through.day == 1 and (frequency != 'Quarterly' or through.month in (1, 4, 7, 10)))
    return through.isoformat()[:7]


def retail(html):
    require(table('18100245') in {url for url, _ in Links(html).items})
    return month(one(re.findall(r'<p id="snapshot">Published month ([0-9-]+) · Statistics Canada</p>', html)))


def wages(text):
    areas = parse_metadata(text)['areas']
    require(set(areas) == set('CA NL PE NS NB QC ON MB SK AB BC'.split()))
    return one(max(month(m) for m in row[measure]['rates'])
               for row in areas.values() for measure in ('average', 'median'))


def saved_month(text, *, path, source=None):
    doc = parse_metadata(text)
    if source:
        require(doc['source'] == source)
    return month(select(doc, path))


def cube(tool, pid, label, path, read, quarterly=False):
    url = STAT + f'dtl!downloadCubeMetaData-nonTraduit.action?pid={pid}01&csvLocale=en'
    frequency = 'Quarterly' if quarterly else 'Monthly'
    scope = 'Quarter starting month' if quarterly else 'Latest reference month'
    return Probe(tool, 'statcan-' + pid, label, url, partial(statcan, pid=pid, frequency=frequency),
                 SITE + tool + '/' + path, read, scope, frequency)


PROBES = (
    Probe('gamblingregulatorwatch', 'cga-licences', 'Curaçao online licences', CGA,
          partial(cga, kind='ogl_registry'), REGISTER, partial(cga, kind='ogl_registry', live=True),
          'Licence PDF link date'),
    Probe('gamblingregulatorwatch', 'cga-enforcement', 'Curaçao enforcement', CGA,
          partial(cga, kind='enforcement_register'), REGISTER,
          partial(cga, kind='enforcement_register', live=True), 'Enforcement PDF link date'),
    Probe('carecompass', 'alberta-history', 'Alberta child care archive · federal catalogue',
          f'https://open.canada.ca/data/api/3/action/package_show?id={AB}', alberta,
          SITE + 'carecompass/alberta-history/data/manifest.json', archive, 'Latest archive quarter end'),
    Probe('servicepromise', 'ssc-incidents', 'SSC critical incidents',
          f'https://open.canada.ca/data/api/3/action/package_show?id={SSC}', incidents,
          SITE + 'servicepromise/incidents/', incident_links, 'English CSV edition month'),
    cube('priceatlas', '18100245', 'Retail prices', '', retail),
    cube('priceatlas', '14100063', 'Employee wages · 22 series', 'work-time/hourly.json', wages),
    cube('inflation-basket', '18100004', 'Monthly CPI', 'data/status.json', partial(saved_month, path=['end'])),
    cube('metroeconomy', '14100459', 'Metro labour force', 'data/summary.json',
         partial(saved_month, path=['through'], source=table('14100459'))),
    cube('fuelwindow', '18100001', 'Monthly fuel prices', 'data/city-prices.json',
         partial(saved_month, path=['edition'], source=table('18100001'))),
    cube('exportneighbours', '12100099', 'Trade with U.S. states', 'states/edition.json',
         partial(saved_month, path=['end'], source='https://www150.statcan.gc.ca/n1/tbl/csv/12100099-eng.zip')),
    cube('vacancywindow', '14100371', 'Monthly vacancies', 'data/index.json',
         partial(saved_month, path=['groups', 'monthly', 'latest'])),
    cube('vacancywindow', '14100441', 'Quarterly vacancies', 'data/index.json',
         partial(saved_month, path=['groups', 'quarterly', 'latest']), quarterly=True),
)
URLS = (WDS,) + tuple(dict.fromkeys(url for probe in PROBES for url in (probe.official, probe.live)))
CSV_URLS = {p.official for p in PROBES if p.frequency}


def inventory(text):
    """Index the official table list once. Keep duplicates so the affected table fails closed."""
    rows = parse_metadata(text)
    require(isinstance(rows, list))
    index = {}
    for row in rows:
        require(type(row['productId']) is int)
        index.setdefault('statcan-' + str(row['productId']), []).append(row)
    return index


def wds_period(rows, *, probe, now):
    # WDS frequencyCode 6 monthly and 9 quarterly. The current table list
    # encodes active cubes as "2". Never infer a period from the release date.
    row, = rows
    require(row['productId'] == int(probe.id.removeprefix('statcan-'))
            and row['frequencyCode'] == {'Monthly': 6, 'Quarterly': 9}[probe.frequency]
            and row['archived'] == '2')
    release = datetime.fromisoformat(row['releaseTime'])
    end = datetime.fromisoformat(row['cubeEndDate'])
    require(end.day == 1 and (probe.frequency != 'Quarterly' or end.month in (1, 4, 7, 10)))
    require(end.date() <= release.date() and release <= now)
    return month(end.strftime('%Y-%m'))


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, deadline, *, retry=True):
    # URLs are code constants. No links discovered in a publisher response are fetched.
    require(url in URLS and url.startswith('https://'))
    limit = WDS_LIMIT if url == WDS else LIMIT
    remaining = min(TIMEOUT, deadline - monotonic())
    if remaining <= 0:
        return None
    request = Request(url, headers={'User-Agent': 'CoolCode edition comparison (+https://coolcode.ca/)'})
    try:
        with build_opener(DirectOnly()).open(request, timeout=remaining) as response:
            require(response.status == 200 and response.headers.get('Content-Range') is None)
            sizes = response.headers.get_all('Content-Length', [])
            require(not sizes or (len(sizes) == 1 and sizes[0].isdecimal() and int(sizes[0]) <= limit))
            body = bytearray()
            while monotonic() < deadline:
                part = response.read1(min(65536, limit + 1 - len(body)))
                if not part:
                    require(not sizes or int(sizes[0]) == len(body))
                    return body.decode('utf-8-sig')
                body.extend(part)
                require(len(body) <= limit)
    except HTTPError as error:
        error.close()
        if retry and error.code in (408, 500, 502, 503, 504) and deadline - monotonic() >= 2:
            return fetch(url, deadline, retry=False)
        print(f'Edition check · HTTP {error.code} · {url}')
    except (OSError, HTTPException, ValueError) as error:
        if retry and not isinstance(error, ValueError) and deadline - monotonic() >= 2:
            return fetch(url, deadline, retry=False)
        print(f'Edition check · {type(error).__name__} · {url}')
    return None


def parse(reader, text):
    if text is not None:
        try:
            return reader(text)
        except (ValueError, TypeError, LookupError, AttributeError, StopIteration,
                csv.Error, RecursionError, OverflowError, AssertionError):
            pass
    return None


def compare(probe, responses, now, cubes=None):
    rows = (cubes or {}).get(probe.id) if probe.frequency else None
    if rows is not None:
        current = parse(partial(wds_period, probe=probe, now=now), rows)
    else:
        current = parse(probe.upstream, responses.get(probe.official))
    published = parse(probe.saved, responses.get(probe.live))
    if current is None or published is None:
        missing = 'both editions' if current == published else 'publisher edition' if not current else 'CoolCode edition'
        state, detail = 'unknown', f'Could not verify {missing}. Check access and the edition format.'
    elif max(current, published) > now.date().isoformat()[:len(current)] or current < published:
        state, detail = 'review', 'Unexpected edition order. Check both dates with the publisher.'
    elif current > published:
        state, detail = 'behind', f'Publisher lists {current}. CoolCode shows {published}. Review the difference.'
    else:
        state, detail = 'match', f'{probe.scope} agrees. Values and revisions need separate checks.'
    result = dict(id=probe.id, label=probe.label, url=probe.official, current=current, published=published,
                  state=state, detail=detail, checked_at=now.isoformat())
    if probe.frequency:
        result['url'] = table(probe.id.removeprefix('statcan-'))
        result['metadata_url'] = WDS if rows is not None else probe.official
        if current is None:
            result['detail'] = ('Statistics Canada table identity, frequency or period could not be verified.'
                                if rows is not None else 'No usable Statistics Canada inventory or table metadata.')
    return result


def observe(now):
    """Use one short, credential-free GET per distinct URL, including on shared profiles."""
    now = now.astimezone(timezone.utc)
    deadline = monotonic() + BUDGET
    with ThreadPoolExecutor(max_workers=8) as pool:
        read = partial(fetch, deadline=deadline)
        initial = [url for url in URLS if url not in CSV_URLS]
        responses = dict(zip(initial, pool.map(read, initial)))
        cubes = parse(inventory, responses.pop(WDS)) or {}
        # If the public catalogue is inaccessible or lacks an entry, use the
        # original fixed metadata URL. Never override conflicting table data.
        missing = [p.official for p in PROBES if p.frequency and p.id not in cubes]
        responses.update(zip(missing, pool.map(read, missing)))
    result = {}
    for probe in PROBES:
        result.setdefault(probe.tool, []).append(compare(probe, responses, now, cubes))
    return result
