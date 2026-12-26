"""Regression fixtures for equal-count swaps, suppressed slots and retained sources."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import import_checks
from import_checks import REGIONS
from series_imports import CHECKS, COMPANIONS

DAY = '2026-12-16'
NOW = DAY + 'T02:00:00Z'
PAST = '2026-12-15T02:00:00Z'
DIGEST = 'a' * 64
SOURCE = 'https://open.canada.ca/data/dataset/'
PUBLICATION = 'https://crtc.gc.ca/eng/internet/pub/20260331.htm'


class SeriesImports(unittest.TestCase):
    def accepts(self, path, doc, valid=True):
        tool = path.split('/')[0]
        issues = import_checks.check_import(tool, '/' + path, doc)
        self.assertEqual(issues, [] if valid else ['Check ' + CHECKS[path][0]], path)

    def test_providers_can_offer_several_services(self):
        path = 'broadbandatlas/data/index.json'
        doc = dict(gridDate=DAY, coverageDate=DAY, built=DAY, regions=[[r, r, 1] for r in REGIONS],
                   services=[['p', 'Wireless'], ['p', 'DSL']], technologies=['DSL', 'Wireless'], funds=['A'])
        self.accepts(path, doc)
        doc['technologies'][1] = 'Mobile'
        self.accepts(path, doc, False)

    def test_tiles_are_local_to_provinces(self):
        path = 'broadbandatlas/data/mobile/index.json'
        reg = {r: dict(providers=['A'], rows=3, segments=2, tiles=['-20_1', '-20_2'], fileDate=DAY)
               for r in REGIONS}
        doc = dict(processed=DAY, sha256=DIGEST, regions=reg)
        self.accepts(path, doc)
        reg['ON']['tiles'][0] = '-20_2'
        self.accepts(path, doc, False)
        reg['ON']['tiles'][0] = '-20_1'
        reg['ON']['segments'] = 4
        self.accepts(path, doc, False)

    def test_broadband_columns_stay_on_their_worksheets(self):
        path = 'telecompulse/data/manifest.json'
        measures = [['fixed', '50/10/U', 'Fibre', 1], ['gigabit', 'Gigabit', 'Gb', 1],
                    ['lte', 'LTE', 'LTE', 2], ['nr', 'NR', '5G', 2]]
        doc = dict(provinces={r: r for r in REGIONS}, measures=measures, places=2, prices=3)
        self.accepts(path, doc)
        measures[1][-1], measures[3][-1] = 2, 1
        self.accepts(path, doc, False)

    def test_comparison_gaps_share_day_axis(self):
        path = 'onionpulse/data/snapshot.json'
        world = {k: [4, None] for k in 'relay bridge relays bridges advertised used addresses traffic'.split()}
        for group in ('small', 'medium', 'large', 'timeouts', 'failures'):
            for key in ('count', 'public', 'onion'):
                world[group + '_' + key] = [2, None]
        doc = dict(world=world, days=2, refreshed=DAY, first='2026-12-15', countries={'ca': ['relay']})
        self.accepts(path, doc)
        world['small_public'].reverse()
        self.accepts(path, doc, False)
        world['small_public'].reverse()
        world['addresses'].pop()
        self.accepts(path, doc, False)

    def test_optional_breakdown_must_reconcile_each_day(self):
        path = 'blockedorgone/snapshots.json'
        case = dict(id='a', since='2026-12-14', until=DAY, days=2, capturedAt=NOW, networks={},
                    rows=[dict(date='2026-12-14', ok=4, anomaly=2, confirmed=0, failure=1)])
        self.accepts(path, [case])
        case['networks'] = {'1': {'2026-12-14': [2, 2, 0, 0]}, '2': {'2026-12-14': [2, 0, 0, 1]}}
        self.accepts(path, [case])
        case['networks']['1']['2026-12-14'] = [3, 1, 0, 0]
        self.accepts(path, [case], False)
        case.update(networks={}, rows=[dict(case['rows'][0], date=DAY)])
        self.accepts(path, [case], False)
        path = 'blockedorgone/data-status.json'
        doc = dict(oldest_retrieval=PAST, rolling_cases={'a': NOW, 'b': PAST})
        self.accepts(path, doc)
        self.accepts(path, dict(doc, oldest_retrieval=NOW), False)

    def test_repeated_serial_can_have_two_distinct_notice_paths(self):
        path = 'exploitgraveyard/data/canada.json'
        rows = [dict(path=p, serial='same', matched=['ABC'], cves=['ABC'], updated=DAY) for p in ('a', 'b')]
        doc = dict(notices=rows, matchedCVEs=1, matchedNotices=2, latest=DAY, checked=NOW)
        self.accepts(path, doc)
        rows[0]['cves'] = ['XYZ']
        self.accepts(path, doc, False)

    def test_catalogue_year_and_optional_scores(self):
        path = 'exploitgraveyard/data/kev.json'
        row = dict(id='CVE-2005-1234', year=2005, added=DAY, due='2027-01-01')
        self.accepts(path, dict(rows=[row], released=NOW, built=NOW))
        self.accepts(path, dict(rows=[dict(row, year=2026)], released=NOW, built=NOW), False)
        path = 'patchsignal/kev.json'
        row.update(score=None)
        doc = dict(rows=[row], kevDate=NOW, built=NOW, epssDate=DAY, featuredScores={})
        self.accepts(path, doc)
        row.update(score=[0.2, 0.6])
        doc['featuredScores'][row['id']] = [0.6, 0.2]
        self.accepts(path, doc, False)
        row.update(score=[0.6, 0.2])
        self.accepts(path, doc)

    def test_monthly_and_quarterly_axes_cross_years(self):
        path = 'patchsignal/months.json'
        rows = [dict(month=m, count=5, checked=DAY) for m in ['2025-12', '2026-01']]
        doc = dict(first='2025-12', latest='2026-01', months=rows, count=2, refreshed=1, checked=NOW)
        self.accepts(path, doc)
        rows[1]['month'] = doc['latest'] = '2026-02'
        self.accepts(path, doc, False)
        path = 'registrarwatch/data/index.json'
        doc = dict(quarters=['2026-02-01', '2025-11-01'], updated=DAY, checked_at=NOW)
        self.accepts(path, doc)
        doc['quarters'][1] = '2025-08-01'
        self.accepts(path, doc, False)

    def test_rounded_channels_and_report_url(self):
        path = 'abusepulse/data/snapshots.json'
        record = dict(start='2025-10-01', end='2026-03-31', source=PUBLICATION, channels={'email': 100},
                      sms={'a': 33, 'b': 33, 'c': 33})
        doc = dict(reviewed=DAY, periods=[record])
        self.accepts(path, doc)
        record['channels']['email'] = 55
        self.accepts(path, doc, False)
        path = 'abusepulse/data/source-status.json'
        doc = dict(period_end=record['end'], source=PUBLICATION, checked_at=DAY)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, period_end='2026-09-30'), False)

    def test_shared_page_different_codes(self):
        path = 'governmentmemory/records.json'
        records = [dict(code=c, title='t', institution='i', link='same', modified=DAY) for c in ('A', 'B')]
        doc = dict(records=records, retrievedAt=NOW, built=DAY)
        self.accepts(path, doc)
        records[1]['code'] = 'A'
        self.accepts(path, doc, False)

    def test_disclosure_shards_and_catalogue(self):
        for slug, kind, prefix in [('ministersays', 'question-period', 'fields'),
                                   ('wrongdoings', 'wrongdoing', 'search')]:
            path = slug + '/data/manifest.json'
            doc = dict(kind=kind, institutions=2, count=201, dataset=SOURCE + slug,
                       csv=SOURCE + slug + '/resource/a', latest=DAY, modified=DAY, generated=NOW,
                       shards=[prefix + '-00.json.gz', prefix + '-01.json.gz'])
            self.accepts(path, doc)
            self.accepts(path, dict(doc, count=200), False)
            self.accepts(path, dict(doc, dataset=SOURCE + 'other'), False)
            self.accepts(path, dict(doc, shards=doc['shards'][::-1]), False)

    def test_bilingual_directory_uses_reporting_code(self):
        path = 'algorithmwatch/register.json'
        records = [dict(id='2526-ORG-' + key, name='a', nameFr='b', organization='org',
                        description='a', descriptionFr='b') for key in ('001', '002')]
        doc = dict(catalogue=SOURCE + 'a', source=SOURCE + 'a/resource/file', sha256=DIGEST,
                   records=records, updated=DAY, built=DAY)
        self.accepts(path, doc)
        records[1]['organization'] = 'other'
        self.accepts(path, doc, False)

    def test_removal_index_boundary(self):
        path = 'datasetexplorer/opendatagraveyard/data/manifest.json'
        doc = dict(mode='graveyard', newest=DAY, built=DAY, publisherDate=DAY, count=12000,
                   shards=[], index=['index-0.json.gz'])
        self.accepts(path, doc)
        self.accepts(path, dict(doc, count=12001), False)

    def test_dated_trail_extracts(self):
        path = 'trailglass/data/status.json'
        regions = {r: dict(source_updated=DAY, retrieved_at=NOW, segments=3)
                   for r in 'toronto vancouver langley halifax surrey saanich hamilton kitchener waterloo'.split()}
        regions['surrey'].update(source_updated='2026-12-12', retrieved_at=PAST)
        doc = dict(regions=regions, oldest_retrieval=PAST)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, oldest_retrieval=NOW), False)

    def test_wreck_map_features_are_not_unique(self):
        path = 'shipwrecks/data/nearby.json'
        rows = [dict(id=code, mapId=2, point=[-62, 43]) for code in ('a', 'b')]
        rows.append(dict(id='on-fathom-2', mapId=None, point=[-81, 45]))
        meta = dict(mapped=3, count=5, atlasMapped=4, csvSha256=DIGEST, sourceUpdated=PAST,
                    checked=NOW, ontarioCount=1)
        doc = dict(rows=rows, meta=meta)
        self.accepts(path, doc)
        rows[0]['point'].reverse()
        self.accepts(path, doc, False)
        rows[0]['point'].reverse()
        rows[0]['id'] = 'b'
        self.accepts(path, doc, False)

    def test_selected_heritage_coverage(self):
        path = 'forgottenplaces/data/manifest.json'
        doc = dict(sourceRows=4, count=3, catalogUrl=SOURCE + 'file', downloadUrl=SOURCE + 'file/resource/data',
                   themes={'a': 'A'}, designations=['A'], sourceSha256=DIGEST, provinces=dict.fromkeys(REGIONS),
                   builtAt=NOW, extractDate=DAY, resourceDate=DAY)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, downloadUrl=SOURCE + 'file2/resource/data'), False)

    def test_photo_accessions_and_coordinates(self):
        path = 'halifaxtimelens/data/photos.json'
        rows = [['a', 'series1', 1955, 44.7, -63.5, ''], ['b', 'series2', 2001, 44.7, -63.5, '']]
        doc = dict(photos=rows, count=2, retrieved=DAY)
        self.accepts(path, doc)
        rows[1][1] = 'series1'
        self.accepts(path, doc, False)

    def test_licence_export_timestamp(self):
        path = 'langleytrades/data/status.json'
        doc = dict(coverage='full', mapped=5, licences=7, retrieved='20261216T020000Z', retrieved_at=NOW)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, retrieved_at=PAST), False)

    def test_camera_retention_preserves_older_stamp(self):
        path = 'highwayframe/data/status.json'
        areas = {r: dict(cameras=1, retained=False, retrieved=NOW) for r in 'bc calgary toronto ns nl van surrey'.split()}
        areas['bc'].update(retained=True, retrieved=PAST)
        doc = dict(areas=areas, retrieved=PAST, cameras=7, highways=1)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, cameras=6), False)
        self.accepts(path, dict(doc, retrieved=NOW), False)

    def test_shared_tables_cannot_cross_regions(self):
        path = 'violationsheet/data/status.json'
        groups = ['NB NL NS PE', 'QC', 'ON', 'MB', 'SK', 'AB', 'BC', 'NT NU YT']
        rows = [dict(code=code, count=2, table=f'35-10-0{num}-01', source=f'https://stats/?pid=35100{num}01')
                for num, group in enumerate(groups, 178) for code in group.split()]
        doc = dict(services=26, through=2025, released=DAY, retrieved=NOW, checked_at=NOW, regions=rows)
        self.accepts(path, doc)
        rows[6]['code'], rows[7]['code'] = rows[7]['code'], rows[6]['code']
        self.accepts(path, doc, False)

    def test_satellite_epoch_and_elliptical_elements(self):
        path = 'satpasses/elements.json'
        orbit = dict(NORAD_CAT_ID=1, MEAN_MOTION=10, EPOCH=NOW, INCLINATION=95,
                     ECCENTRICITY=0.05, ARG_OF_PERICENTER=300, RA_OF_ASC_NODE=250, MEAN_ANOMALY=0)
        doc = dict(objects=[dict(name='sample', omm=orbit)])
        self.accepts(path, doc)
        orbit['ECCENTRICITY'] = 1
        self.accepts(path, doc, False)

    def test_observation_index_matches_details(self):
        path = 'skyarchive/catalog.json'
        fields = {'Observation ID': 'row', 'Telescope': 'H', 'Product type': 'Image',
                  'Observation start (UTC)': DAY, 'Sample checked (UTC)': DAY}
        row = dict(a='H', b='Image', c='Galaxy', title='Galaxy', date=DAY, fields=fields)
        doc = dict(records=[row, dict(row, fields=dict(fields, **{'Observation ID': 'other'}))],
                   coverage='2 observations · 1 targets', updated=DAY)
        self.accepts(path, doc)
        fields['Observation start (UTC)'] = '2026-10-10'
        self.accepts(path, doc, False)

    def test_partial_capture_keeps_its_date(self):
        path = 'nasa/data/index.json'
        status = dict(kp='ok', sun='ok', earth='ok', events='ok', asteroids='ok', apod='unavailable')
        row = dict(date=DAY, captured=NOW, status=status,
                   coverage=dict(apod_days=7, asteroid_days=7, space_weather_days=30))
        doc = dict(built=NOW, captures=[row])
        self.accepts(path, doc)
        row['captured'] = PAST
        self.accepts(path, doc, False)

    def test_feature_totals_per_body(self):
        path = 'otherworldnames/data-status.json'
        doc = dict(features=12, bodies=dict(Moon=10, Mars=2))
        self.accepts(path, doc)
        self.accepts(path, dict(doc, bodies=dict(Moon=10, Venus=2)), False)

    def test_insolvency_workbook_identity_and_vintages(self):
        path = 'insolvencyatlas/data-status.json'
        root = 'https://ised-isde.canada.ca/'
        sources = {
            'counts': dict(dataset=SOURCE.replace('/data/', '/data/en/') + '746709f1-c729-44a1-ba84-7be5eadd3664',
                           file=root + 'historical_insolvency_statistics_monthly_sept_2026.xlsx', retrieved_at=PAST),
            'rates': dict(dataset=SOURCE.replace('/data/', '/data/en/') + '0e52f1b0-089a-430e-bbd1-1367d7328a2e',
                          file=root + 'insolvency_rates_2025_en.xls', retrieved_at=NOW)}
        doc = dict(sources=sources, oldest_retrieval=PAST, filings_through='2026-09', rates_through='2025')
        self.accepts(path, doc)
        self.accepts(path, dict(doc, oldest_retrieval=NOW), False)
        self.accepts(path, dict(doc, sources={'counts': sources['rates'], 'rates': sources['counts']}), False)

    def test_monthly_balances_separate_from_rounded_rates(self):
        path = 'insolvencyatlas/data-status.json'
        filename, _, check = COMPANIONS[path]
        self.assertEqual(filename, 'insolvencyatlas/snapshot.json')
        status = dict(sources={'counts': 'a', 'rates': 'b'}, filings_through='1987-02', rates_through='2025')
        areas = {key: key for key in REGIONS | {'CA'}}
        keys = ['insolvency', 'bankruptcy', 'proposal']
        values = {prefix + '-' + k: [n, n] for prefix, row in
                  [('total', [9, 6, 3]), ('consumer', [5, 4, 1]), ('business', [4, 2, 2]), ('corporate', [1, 0, 1])]
                  for k, n in zip(keys, row)}
        counts = dict(areas=areas, periods=['1987-01', '1987-02'], values={k: deepcopy(values) for k in areas})
        counts['values']['NU']['business-bankruptcy'][0] = None
        rates = {book: dict(areas=areas, periods=['2024', '2025'],
                            values={k: dict(insolvency=[1.1, 1.4], bankruptcy=[0.6, 1.0], proposal=[0.6, 0.4])
                                    for k in areas})
                 for book in ['consumer-regions', 'business-regions', 'consumer-metros',
                              'business-metros', 'business-sectors']}
        doc = dict(version=1, sources=status['sources'], counts=counts, rates=rates)
        self.assertTrue(check(status, doc))
        self.assertFalse(check(status, dict(doc, sources={'counts': 'c', 'rates': 'b'})))
        row = counts['values']['BC']['total-bankruptcy']
        row[0] += 1
        row[1] -= 1
        self.assertFalse(check(status, doc))
        row[:] = [6, 6]
        counts['values']['SK']['corporate-proposal'].pop()
        self.assertFalse(check(status, doc))
        counts['values']['SK']['corporate-proposal'].append(1)
        self.assertTrue(check(status, doc))
        rates['business-metros']['periods'][0] = '2023'
        self.assertFalse(check(status, doc))

    def test_backfill_attempts_do_not_count_as_observations(self):
        path = 'routearchaeologist/collectors/status.json'
        doc = dict(first='2025-01-01', latest='2026-12-15', checked=NOW, samples=2, stations=2)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, latest=DAY), False)
        row = [1, None, 1, 0]
        history = dict(checkedDates=['2025-01-01', '2025-04-01'],
                       observations={'2025-01-01': {'old': row}, '2026-12-15': {'a': row, 'b': row}})
        name, _, check = COMPANIONS[path]
        self.assertEqual(name, 'routearchaeologist/collectors/history.json')
        self.assertTrue(check(doc, history))
        self.assertFalse(check(dict(doc, stations=3), history))
        history['observations']['2025-01-01']['old'] = [1, 1, 0]
        self.assertFalse(check(doc, history))

    def test_incomplete_seasons_excluded(self):
        path = 'stormtracks/data-status.json'
        doc = dict(sourceUpdated=DAY, retrieved=DAY, firstSeason=1851, lastSeason=2025,
                   positions=120000, tracks=2200, harbourWindows=2)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, lastSeason=2026), False)

    def test_two_lunar_sites_include_example(self):
        path = 'otherworldnames/crater-light-status.json'
        doc = dict(retrieved='2026-12-03', retrieved_at='2026-12-03T12:00:00Z', coverage_start='2026-11-26',
                   coverage_end='2027-04-02', evenings=284)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, evenings=256), False)
        self.accepts(path, dict(doc, coverage_end='2027-04-01'), False)
