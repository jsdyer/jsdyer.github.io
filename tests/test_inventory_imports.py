"""Exercise published inventory checks with small, synthetic archives."""
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import import_checks
from inventory_imports import CHECKS, checksum

AT = '2026-07-01T04:00:00Z'
LATER = '2026-07-02T04:00:00Z'
DAY = AT[:10]
SHA = 'f' * 64
FILE = 'archive/2026-07/20260701T040000Z-' + 'a' * 20 + '.json.gz'


def receipt(**fields):
    row = dict(captured_at=AT, file=FILE, id='a' * 20, kind='forecast', source_sha256=SHA,
               provenance='prospective')
    return dict(archive_began=AT, last_capture=AT, collection=dict(checked_at=AT),
                receipts=[dict(row, **fields)], observations={}, archive_count=1)


def archive(row, **fields):
    changes = dict(added=1, removed=0, changed=0, examples=[dict(kind='added', after=row)])
    return dict(records=[row], records_sha256=checksum([row], sort=True), changes=changes,
                captured_at=AT, checked_at=AT, **fields)


class InventoryChecks(unittest.TestCase):
    def check(self, path, good, *damaged):
        label, predicate = CHECKS[path]
        self.assertTrue(predicate(good), path)
        with patch.dict(import_checks.CHECKS, CHECKS):
            for i, doc in enumerate(damaged):
                with self.subTest(path=path, damaged=i):
                    issues = import_checks.check_import(path.split('/')[0], 'https://coolcode.ca/' + path, doc)
                    self.assertEqual(issues, ['Check ' + label])

    def test_tide_forecast_and_observation_must_share_the_same_gauge(self):
        url = 'https://example.org/api/v1/stations/abc/data?time-series-code='
        start = datetime.fromisoformat(AT.replace('Z', '+00:00'))
        points = [dict(target=(start + timedelta(hours=i)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                       value=0.0, reviewed=False) for i in range(1, 49)]
        d = receipt(entity='007', items=points, units='m', source_url=url+'wlp', series='wlp')
        obs = dict(captured_at=AT, file=FILE.replace('a'*20, 'b'*20), target=AT, reviewed=True,
                   value=0.1, source_url=url+'wlo')
        key = '007|' + AT
        d.update(archive_count=2, observations={key:obs})
        self.check('tidereceipt/data/index.json', d, dict(d, archive_count=1),
                   dict(d, observations={key:dict(obs, source_url=url.replace('abc','xyz')+'wlo')}),
                   dict(d, observations={key:dict(obs, target=LATER)}),
                   dict(d, receipts=[dict(d['receipts'][0], items=[points[1]] + points[1:])]))

    def test_ontario_delivery_clock_stays_on_est_in_summer(self):
        item = dict(target='2026-07-01T05:00:00Z', delivery_hour=1, delivery_date=DAY, value=123)
        def doc(point):
            return receipt(entity='ontario', items=[point], issued_at=AT, units='MW',
                           source_url='https://example.org/PUB_Adequacy3_20260701.xml')
        d = doc(item)
        self.check('gridreceipt/data/index.json', d, doc(dict(item, delivery_hour=2)),
                   doc(dict(item, target='2026-07-02T05:00:00Z', delivery_date='2026-07-02')),
                   doc(dict(item, target=LATER)), dict(d, receipts=[dict(d['receipts'][0], id='f'*20)]))

    def test_gdp_sequence_and_rates(self):
        sectors = ('all', 'goods', 'services')
        series = {k:[0]*5+[10] for k in sectors}
        first = dict(month='2025-12', published='2026-02-01', series=series)
        second = dict(month='2026-01', published='2026-03-01', series=series, method='derived',
                      vectors=dict(zip(sectors, (1,2,3))), levels={k:[100]*6+[110] for k in sectors})
        def doc(**updates):
            return dict(checked=DAY, releases=[first, dict(second, **updates)])
        self.check('releasereceipt/receipts.json', doc(), doc(month='2026-02'),
                   doc(series=dict(series, goods=[0]*6)), doc(vectors=dict(second['vectors'], goods=3)))

    def test_watchlist_replays_old_value_even_with_valid_event_digest(self):
        period = '2026-01-01'
        first = dict(period=period, observed_at=AT, release_time=AT, value=2, status=0, scalar=1, symbol='')
        second = dict(first, observed_at=LATER, release_time=LATER, value=3)
        history = {period:[first,second], '2025-12-01':[dict(first, period='2025-12-01')]}
        def event(point, kind, old):
            payload = dict(vector='123', period=period, observed_at=point['observed_at'], type=kind,
                           old=old, value=point['value'], release_time=point['release_time'])
            return dict(payload, id=hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:24])
        a, b = event(first, 'initial capture', None), event(second, 'revision', 2)
        d = dict(started_at=AT, checked_at=LATER, events=[a,b],
                 series={'123':dict(definition=dict(vector=123), history=history)})
        self.check('releasereceipt/watchlist.json', d, dict(d, events=[a]),
                   dict(d, events=[a, event(second, 'revision', 1)]), dict(d, events=[a, dict(b, id='a'*24)]))

    def test_legal_unit_counts_and_federal_section_digests(self):
        d = dict(documents=[dict(id='a', units=3, state='changed')], baseline=False,
                 document_count=1, record_count=3, change_count=2)
        self.check('lawdelta/data/index.json', d, dict(d, change_count=0), dict(d, record_count=4))
        text = [['note','Heading'],['text','4 section text']]
        key = checksum(text)
        edition = dict(kind='xml', id='xml-'+DAY, current_to=DAY, sha256=SHA,
                       sections={'4':key}, retrieved_at=AT)
        d = dict(checked_at=AT, texts={key:text}, sections=['4'], editions=[edition],
                 latest_xml_id=edition['id'], xml_checked_sha256=SHA, xml_current_to=DAY)
        self.check('lawdelta/data/federal/privacy-act.json', d, dict(d, texts={key:text[:1]}),
                   dict(d, sections=['5'], editions=[dict(edition, sections={'5':key})]))

    def test_provincial_titles_can_recur_at_different_urls(self):
        records = [['Act','a'],['Act','b']]
        diff = dict(previous=AT, added=records[:1], absent=[['Earlier','c']])
        d = dict(checked_at=LATER, source='index', pages=[['index',SHA]], records=records, comparison=diff)
        for code in ('mb','nb','nl','ns'):
            self.check(f'lawdelta/data/provinces/{code}.json', d, dict(d, records=records[:1]*2),
                       dict(d, comparison=dict(diff, absent=records)), dict(d, comparison=dict(diff, added=diff['absent'])))

    def test_census_change_samples_digests_and_totals(self):
        r = dict(id='a', status='ok', cookies=[], requests=[{}], third_party_domains=[],
                 cookie_count=0, request_count=1, third_party_count=0)
        d = archive(r)
        swapped = dict(kind='changed', before=dict(r,id='b'), after=r)
        self.check('govtrackercensus/data/current.json', d, archive(dict(r, cookie_count=1)),
                   dict(d, records_sha256=SHA), dict(d, changes=dict(d['changes'], examples=[])),
                   dict(d, changes=dict(added=0, changed=1, removed=0, examples=[swapped])))

    def test_ranking_edition_and_derived_countries(self):
        rank = dict(selected=1, ranked_limit=1, ranking=dict(list_id='a', configuration=dict(endDate=DAY)))
        def doc(**updates):
            row = dict(id='example.invalid', domain='example.invalid', groups=['Tranco sample'], list_id='a',
                       addresses=[], ranking_date=DAY, countries=['Unknown'])
            return archive(dict(row, **updates), ranking=rank)
        self.check('maplehosting/data/current.json', doc(), doc(list_id='b'), doc(countries=['CA']))

    def test_provider_rollups(self):
        sample = dict(rate=1,samples=1)
        status = dict(valid=1, unknown=0, invalid=0, checked=1, total_announced=1, checks=[{}], valid_pct=100)
        row = dict(id='AS1', asn=1, ipv6=sample, dnssec=sample, ipv6_rate=1, dnssec_rate=1,
                   ipv6_samples=1, dnssec_samples=1, rpki_valid=100, rpki=status)
        self.check('ispreportcard/data/current.json', archive(row), archive(dict(row, asn=2)),
                   archive(dict(row, ipv6_samples=2)), archive(dict(row, rpki=dict(status, unknown=1))))

    def test_transition_ending_point_matches_pair(self):
        row = dict(id='v', probe=1, root='a', instance='B', asn=1, timestamp=AT)
        event = dict(probe=1, root='a', asn=1, before='A', after='B', previous_time='2026-07-01T03:00:00Z', time=AT)
        d = archive(row, selected_probes=[dict(probe=1)], transitions=[event])
        self.check('anycastcompass/data/current.json', d, dict(d, transitions=[dict(event, root='b')]),
                   dict(d, transitions=[dict(event, after='C')]), dict(d, transitions=[dict(event, previous_time=AT)]))

    def test_software_release_history(self):
        row = dict(repository='owner/p', release_id=1, published_at=AT, id='p',
                   url='https://github.com/owner/p/releases/tag/v1',
                   source='https://api.github.com/repos/owner/p/releases/latest')
        d = dict(records=[row], checked_at=LATER, history=[dict(row,first_observed_at=AT)])
        self.check('rackexpiry/data/github-releases.json', d, dict(d, records=[dict(row,release_id=2)]),
                   dict(d, history=d['history']*2), dict(d, records=[dict(row, source='other')]))

    def test_directory_dates_and_issuer_totals(self):
        d = dict(first=DAY, latest_change=DAY, retrieved=DAY, count=1, editions=[dict(date=DAY, rows=[{}])],
                 certificates={'A':dict(date=DAY, count=1, issuers={'I':1})})
        self.check('gc-subdomain-watch/data.json', d, dict(d, editions=d['editions']*2),
                   dict(d, certificates={'A':dict(date=DAY, count=1, issuers={'I':2})}))
        row = dict(title='A', years={'2026':dict(date=DAY)}, cdx_checked=DAY)
        d = dict(captures=1, records=[row])
        self.check('gc-domain-graveyard/data.json', d, dict(d, captures=2),
                   dict(d, records=[dict(row,years={'2025':dict(date=DAY)})]))

    def test_capture_windows_and_grade_availability(self):
        d = dict(tracking_since=AT, built=LATER, tracked_domains=6, captures=[dict(id=AT[:13], captured=AT)],
                 block_times={'a':dict(blockedAtFirstCheck=1, blockedLater=2, notBlocked=3, medianHours=1)})
        self.check('shieldcheck/data/index.json', d, dict(d, tracked_domains=5), dict(d, captures=d['captures']*2))
        rows = [dict(host='A',observatory_state='ready'),dict(host='B',observatory_state='collection_paused')]
        d = dict(available_count=1, record_count=2, config_sha256=SHA, sites=rows)
        self.check('govgrade/data/index.json', d, dict(d, available_count=2), dict(d, sites=[rows[0],dict(rows[1],host='A')]))

    def test_property_site_ids_and_ambiguous_regions(self):
        d = dict(groups=sorted(import_checks.REGIONS), count=3, properties=1, mapped=2,
                 siteRegions={'00000001':'BC','00000002':None})
        self.check('federal-property-atlas/data/status.json', d, dict(d, siteRegions={'1':'BC'}),
                   dict(d, mapped=4), dict(d, siteRegions={'00000001':'XX'}))

    def test_observation_dates_and_anchor_identity(self):
        a = dict(anchor=1, probe=2, measurement=3)
        d = dict(dates=[DAY], start=DAY, end=DAY, retrieved=DAY, anchors=[a])
        self.check('boomerang-meter/data/status.json', d, dict(d, dates=[DAY,DAY]),
                   dict(d, anchors=[a,dict(anchor=2,probe=3,measurement=3)]))
        d = dict(areas={'A':3,'B':2}, records=5, period=dict(start=DAY,end=DAY), captured_at=AT, checked_at=LATER)
        self.check('mushroomcalendar/data/index.json', d, dict(d, records=4), dict(d, captured_at=LATER, checked_at=AT))
