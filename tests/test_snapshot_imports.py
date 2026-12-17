"""Check record links in same-sized editions as well as changed totals."""
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import snapshot_imports as snapshots


START = '2026-12-01T00:00:00Z'
NEXT = '2026-12-01T01:00:00Z'
STOP = '2026-12-02T00:00:00Z'
EDITION = dict(captured_at=NEXT, checked_at=STOP, status='ready', schema=1)


def digest(value):
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return sha256((payload + '\n').encode('utf-8')).hexdigest()


class SnapshotImports(unittest.TestCase):
    def rejected(self, rule, *args):
        # The monitor treats malformed fields and negative validation results
        # alike. A thrown assertion or unrelated exception still fails the test.
        try:
            ok = rule(*args)
        except (KeyError, TypeError, ValueError):
            return
        self.assertFalse(ok)

    def test_crtc_allows_multiple_rulings_on_same_song(self):
        info = dict(count=2, edition='2026-10-22', retrieved='2026-12-01',
                    source='https://open.canada.ca/data/download/selections.csv')
        row = ['Title', 'Artist', 'Yes'] + [''] * 7
        alternate = ['Title', 'Artist', 'No'] + [''] * 7
        self.assertTrue(snapshots.songs(info, [row, alternate]))
        self.rejected(snapshots.songs, info, [row, alternate[:-1]])
        self.rejected(snapshots.songs, info, [row, ['Title', 'Artist', 'Maybe'] + [''] * 7])
        self.rejected(snapshots.songs, dict(info, edition='2026-12-03'), [row, alternate])

    def test_capture_network_year_and_text_bounds(self):
        url = 'https://example.ca/'
        row = dict(count=3, versions=2, first=['19961031114201', url], last=['19961221161930', url],
                   text=dict(stamp='19961107160000', url=url))
        data = {'halifax': {'1996': row}}
        info = dict(sources={'halifax': {}, 'victoria': {}}, configured_networks=2,
                    indexed_networks=1, count=3, samples=1, start='1996-10-31', end='1996-12-21')
        self.assertTrue(snapshots.captures(info, data))
        self.rejected(snapshots.captures, info, {'ottawa': data['halifax']})
        self.rejected(snapshots.captures, info, {'halifax': {'1997': row}})
        for changed in (dict(row, versions=4), dict(row, text={'stamp': '19961222000000'}),
                        dict(row, text={'stamp': '19961131000000'}), dict(row, text=None)):
            self.rejected(snapshots.captures, info, {'halifax': {'1996': changed}})

    def test_outage_peers_recent_cases_and_bulletin_sum(self):
        primary = dict(start='2022-09-24', end='2022-10-03', peer='fiona-pei', region='583',
                       bulletins=[{'day': '2022-09-24'}])
        peer = dict(primary, peer='fiona', region='584')
        recent = dict(start='2026-12-01', end='2026-12-02', region='583', bulletins=[])
        data = dict(retrieved='2026-12-02', bulletins=2,
                    cases={'fiona': primary, 'fiona-pei': peer, 'recent-fiona': recent})
        info = dict(retrieved=data['retrieved'], cases=2, bulletins=2, regions=2)
        self.assertTrue(snapshots.outages(info, data))
        for change in (dict(primary, peer='unknown'), dict(primary, region='585'),
                       dict(primary, start='2022-10-04'), dict(primary, bulletins=[])):
            self.rejected(snapshots.outages, info, dict(data, cases=dict(data['cases'], fiona=change)))
        self.rejected(snapshots.outages, dict(info, cases=3), data)

    def test_hosted_services_share_network_history_but_need_distinct_ids(self):
        rows = [dict(id='mail', network_domain='dal.ca'), dict(id='docs', network_domain='dal.ca')]
        info = dict(rows=rows, count=2)
        earlier, later = dict(date='2026-12-01'), dict(date='2026-12-02')
        data = dict(last_attempt='2026-12-02', domains={'dal.ca': {'observations': [earlier, later]}})
        self.assertTrue(snapshots.hosted(info, data))
        self.rejected(snapshots.hosted, dict(info, rows=[rows[0], rows[0]]), data)
        self.rejected(snapshots.hosted, info, dict(data, domains={'other.ca': data['domains']['dal.ca']}))
        for dates in ([later, earlier], [earlier, earlier], [earlier, dict(date='2026-12-03')]):
            self.rejected(snapshots.hosted, info, dict(data, domains={'dal.ca': {'observations': dates}}))

    def test_daily_tides_match_station_ids_and_exclude_ending_instant(self):
        status = dict(start=START, through=STOP, retrieved=NEXT, source='CHS IWLS', stations=2, records=4)
        station = dict(id='vancouver', station_id='07735', source_sha256='a' * 64,
                       events=[dict(kind='low', time=START, height=-.2),
                               dict(kind='high', time='2026-12-01T06:00:00Z', height=3.1)])
        other = dict(station, id='halifax', station_id='00490', source_sha256='b' * 64)
        data = dict(status, stations=[station, other])
        self.assertTrue(snapshots.tide_summary(status, data, True))
        for changed in (dict(other, station_id='07735'), dict(other, id='vancouver'),
                        dict(other, source_sha256='bad')):
            self.rejected(snapshots.tide_summary, status, dict(data, stations=[station, changed]), True)
        for bad in (dict(time=STOP), dict(time=START), dict(height=True), dict(kind='unknown')):
            changed = deepcopy(data)
            changed['stations'][0]['events'][1].update(bad)
            self.rejected(snapshots.tide_summary, status, changed, True)

    def test_historical_lows_include_last_day_and_use_integer_minutes(self):
        minute = int(datetime.fromisoformat(START.replace('Z', '+00:00')).timestamp() // 60)
        status = dict(start='2026-12-01', through='2026-12-02', retrieved='2026-12-03',
                      source_sha256='a' * 64, records=2)
        station = dict(id='harbour', lows=[[minute, -10], [minute + 2879, 80]])
        doc = dict(status, stations=[station])
        self.assertTrue(snapshots.tide_summary(status, doc, False))
        self.rejected(snapshots.tide_summary, status, dict(doc, source_sha256='b' * 64), False)
        self.rejected(snapshots.tide_summary, status, dict(doc, records=1), False)
        for last in ([minute + 2880, 80], [minute + 2879, 0.8], [minute, 20]):
            changed = dict(station, lows=[station['lows'][0], last])
            self.rejected(snapshots.tide_summary, status, dict(doc, stations=[changed]), False)

    def test_birds_verify_source_pair_even_with_fresh_checksum(self):
        info = dict(EDITION, tool='dawnchorus', record_count=2, species_count=1)
        sources = [dict(species='Turdus migratorius', province=p, received=1, retained=1)
                   for p in ('Nova Scotia', 'British Columbia')]
        rows = [dict(id=f'XC{n}', species=s['species'], province=s['province'])
                for n, s in enumerate(sources, 1)]
        data = dict(EDITION, tool='dawnchorus', sources=sources, records=rows, records_sha256=digest(rows))
        self.assertTrue(snapshots.birds(info, data))
        for second in (dict(rows[1], province='Ontario'), dict(rows[1], province='Nova Scotia'), dict(rows[1], id='XC1')):
            records = [rows[0], second]
            self.rejected(snapshots.birds, info, dict(data, records=records, records_sha256=digest(records)))
        self.rejected(snapshots.birds, info, dict(data, records=[rows[0], dict(rows[1], id='XC3')]))
        self.rejected(snapshots.birds, dict(info, checked_at=START), dict(data, checked_at=START))

    def test_radar_traffic_shape_and_country_survive_rehash(self):
        info = dict(EDITION, tool='radarscope', record_count=2, outage_count=0)
        row = dict(country='CA', timestamps=[START, NEXT], aggregation='1h', values=[.7, 1.0])

        def pack(traffic):
            fields = dict(traffic=[traffic], ip_versions=[], outages=[], outage_coverage={'country': 'CA'})
            return dict(EDITION, tool='radarscope', content_sha256=digest(fields), **fields)

        data = pack(row)
        self.assertTrue(snapshots.radar(info, data))
        self.assertTrue(snapshots.radar(info, pack(dict(row, values=[None, 1.0]))))
        self.assertTrue(snapshots.radar(info, pack(dict(row, values=[0., 1.0]))))
        for values in ([True, 1.0], ['0.1', 1.0], [1.01, 1.0], [-.001, 1.0], [None, None]):
            self.rejected(snapshots.radar, info, pack(dict(row, values=values)))
        for altered in (dict(row, country='US'), dict(row, timestamps=[NEXT, START]),
                        dict(row, timestamps=[START, STOP]), dict(row, timestamps=[NEXT, NEXT]),
                        dict(row, values=[1.])):
            self.rejected(snapshots.radar, info, pack(altered))
        self.rejected(snapshots.radar, dict(info, outage_count=1), data)
        self.rejected(snapshots.radar, info, dict(data, traffic=[dict(row, values=[.8, 1.])]))

    def test_specimens_validate_per_region_and_era_even_if_total_matches(self):
        info = dict(tool='museumdrawer', captured_at=START, records=2, record_count=2)
        rows = [dict(id=1, dataset='museum', region='edmonton', era='historic'),
                dict(id=2, dataset='museum', region='edmonton', era='modern')]
        cohorts = [dict(era=r['era'], region=r['region'], loaded=1) for r in rows]
        data = dict(captured_at=START, cohorts=cohorts, records=rows,
                    regions={'edmonton': {}}, datasets={'museum': {}})
        self.assertTrue(snapshots.specimens(info, data))
        for changed in (dict(rows[1], id=1), dict(rows[1], dataset='missing'), dict(rows[1], era='historic')):
            self.rejected(snapshots.specimens, info, dict(data, records=[rows[0], changed]))
        mixed = [dict(cohorts[0], loaded=0), dict(cohorts[1], loaded=2)]
        self.rejected(snapshots.specimens, info, dict(data, cohorts=mixed))
