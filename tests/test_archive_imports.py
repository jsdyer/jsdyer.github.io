"""Archive consistency checks, including same-size edits and valid missing data."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import import_checks
from archive_imports import CHECKS


class ArchiveChecks(unittest.TestCase):
    def check(self, path, good, *bad):
        label, validate = CHECKS[path]
        self.assertTrue(validate(good))
        slug, url = path.split('/')[0], 'https://coolcode.ca/' + path
        with patch.dict(import_checks.CHECKS, CHECKS):
            self.assertEqual(import_checks.check_import(slug, url, good), [])
            for i, document in enumerate(bad):
                with self.subTest(path=path, change=i):
                    self.assertEqual(import_checks.check_import(slug, url, document), ['Check ' + label])

    def test_station_days_and_starts_use_the_local_reporting_month(self):
        dates = [f'2024-02-{i:02}' for i in range(1, 30)]
        files = {'ONE': '2024-02\\ONE_202402_314.log', 'TWO': '2024-02/TWO_202402_001.log'}
        types = dict(PFS=10, SEG=5, PGR=50, PGI=4, COM=60)
        totals = dict(first=dates[0], last=dates[-1], rows=129, count=64, stationDays=58)
        edition = dict(totals, month='2024-02', dates=dates, retrieved='2024-03-16',
                       url='https://example.org/2024/2024-02.zip', archiveBytes=5000, archiveLogs=10,
                       sha256='a' * 64, files=files, types=types)

        def archive(**changes):
            return dict(totals, stations={'ONE': {}, 'TWO': {}}, editions=[dict(edition, **changes)])

        self.check('aircheckdiary/data/archive.json', archive(),
                   archive(types=dict(types, SEG=6, PGR=49)), archive(types=dict(types, COM=61)),
                   archive(files={'ONE': files['TWO'], 'TWO': files['ONE']}),
                   archive(dates=dates[:-1] + [dates[-2]]), archive(stationDays=57),
                   dict(archive(), count=69), dict(archive(), editions=[edition, edition]))

    def test_chart_weeks_may_skip_but_music_categories_share_one_sunday(self):
        chart = dict(latest='2024-03-03', weeks=1, entries=100)
        music = dict(artists=chart, releases=chart, recordings=chart)
        periods = dict(month='2024-02-29', quarter='2023-12-31', half_yearly='2023-12-31', year='2023-12-31')
        good = dict(earliest='2024-02-05', latest='2024-03-03', checked_at='2024-03-05T00:00:00Z',
                    week_count=3, artist_latest='2024-03-03', music=music, calendar_latest=periods)
        self.check('chartwatch/data/status.json', good, dict(good, week_count=5),
                   dict(good, latest='2024-03-02'), dict(good, checked_at='2024-03-03T21:00:00Z'),
                   dict(good, music=dict(music, recordings=dict(chart, latest='2024-02-25'))),
                   dict(good, music=dict(music, artists=dict(chart, entries=True))),
                   dict(good, calendar_latest=dict(periods, month='2024-02-28')),
                   dict(good, calendar_latest=dict(periods, quarter='2024-02-29')))

    def test_launch_filenames_bind_dates_and_hashes_after_rolling_retention(self):
        a = dict(file='20260801T000000Z-aaaaaaaa.json', capturedAt='2026-08-01T00:00:00Z',
                 sha256='a' * 64, count=21, partial=False)
        b = dict(file='20260802T000000Z-bbbbbbbb.json', capturedAt='2026-08-02T00:00:00Z',
                 sha256='b' * 64, count=0, partial=False)
        doc = dict(firstCapturedAt='2026-07-01T00:00:00Z', lastSuccessfulAt=b['capturedAt'],
                   retentionLimit=2, captures=[b, a])
        self.check('launchledger/data/index.json', doc, dict(doc, captures=[a, b]),
                   dict(doc, captures=[dict(b, sha256=a['sha256']), a]),
                   dict(doc, captures=[dict(b, partial=True), a]), dict(doc, retentionLimit=1),
                   dict(doc, captures=[b, b]), dict(doc, lastSuccessfulAt=a['capturedAt']))

    def test_schools_can_open_late_but_costs_belong_to_the_report_year(self):
        earlier = dict(enrolled=16, daily=12.5, salary=None, spending=None)
        last = dict(earlier, salary=50, spending=640)
        a = dict(page=11, printed=201, years={'1894': earlier, '1895': last})
        b = dict(page=12, printed=202, years={'1895': last})

        def ledger(first=a, second=b):
            return dict(start=1894, end=1895, years=[1894, 1895], count=3, schools={'A': first, 'B': second})

        self.check('schoolhouseledger/data/edition.json', ledger(), ledger(second=dict(b, printed=203)),
                   ledger(second=dict(b, years={'1894': earlier})),
                   ledger(dict(a, years={'1894': last, '1895': earlier})),
                   ledger(second=dict(b, years={'1895': dict(last, daily=16.5)})),
                   dict(ledger(), count=4))

    def test_libraries_separate_survey_periods_from_retained_report_verification(self):
        survey = dict(region='Halifax', year='2024-2025', hours_open=712.5, programs=40,
                      program_attendance=None, annual_in_person_visits=2900)
        lab = dict(lab='Central', activity='Studios', year=2024, sessions=0, hours=0)
        hpl = dict(url='https://example.org/hpl', verified='2026-10-15', status='Verified')
        vpl = dict(url='https://example.org/vpl', verified='2026-09-20', status='Source unavailable on last check')
        good = dict(count=2, survey=[survey, dict(survey, region='Western')], labs=[lab],
                    documents=[hpl, vpl], hplSource=hpl['url'], vplSource=vpl['url'] + '#page=12',
                    retrieved=hpl['verified'], coverage='NS 2024-2025 to 2024-2025 · Vancouver 2023–24')
        self.check('libraryworkbench/data/edition.json', good, dict(good, survey=[survey, survey]),
                   dict(good, survey=[survey, dict(survey, year='2024-2026')]),
                   dict(good, labs=[lab, lab]), dict(good, labs=[dict(lab, sessions=False)]),
                   dict(good, documents=[hpl, dict(vpl, status='Verified')]),
                   dict(good, documents=[hpl, dict(vpl, url=hpl['url'])]),
                   dict(good, survey=[survey, dict(survey, region='Western', programs=False)]))

    def test_fcc_attachment_must_belong_to_the_right_device_and_official_exhibit(self):
        index = 'https://fccid.io/ABC-1'
        item = dict(id='123', mirror=index + '/Internal-Photos/photos-123',
                    official='https://apps.fcc.gov/eas/GetApplicationAttachment.html?id=123')
        device = dict(id='ABC-1', index=index, exhibits=[item])

        def filing(*items):
            return dict(devices=[dict(device, exhibits=list(items))])

        self.check('gearautopsy/catalogue.json', filing(item), filing(item, item),
                   filing(dict(item, official=item['official'] + '4')),
                   filing(dict(item, mirror=item['mirror'].replace('ABC-1', 'ABC-10'))),
                   filing(dict(item, mirror=item['mirror'].replace('-123', '-0123'))),
                   dict(devices=[device, device]))

    def test_coordinates_recover_the_degrees_minutes_and_hemisphere(self):
        point = dict(id='a', number=31, latitude_label='49°02′N', longitude_label='109°30′W',
                     latitude=49.033333, longitude=-109.5, diameter=3.8)

        def table(**changes):
            return dict(records=[point, dict(dict(point, id='b', number=32), **changes)], source_sha256='a' * 64)

        self.check('cratershelf/data/catalogue.json', table(), table(longitude=109.5), table(number=31),
                   table(latitude=49.02), table(latitude_label='48°62′N'), table(diameter=float('nan')))

    def test_empty_film_regions_count_but_each_file_has_its_own_region(self):
        a = dict(id='truro', place_id='Q13', records_url='./data/regions/truro-123456789abc.json',
                 bounds=[-64, 44, -63, 46], center=[45, -63.4], records=0, productions=0, places=0)
        b = dict(a, id='halifax', place_id='Q11', records_url='./data/regions/halifax-123456789abc.json',
                 records=4, productions=2, places=2)
        doc = dict(regions=[a, b], total_records=4)
        self.check('screenplaces/data/catalogue.json', doc,
                   dict(doc, regions=[dict(a, records_url=b['records_url']), dict(b, records_url=a['records_url'])]),
                   dict(doc, regions=[a, dict(b, center=b['center'][::-1])]),
                   dict(doc, regions=[a, dict(b, places=1)]), dict(doc, total_records=3))

    def test_ephemera_requires_both_distinct_input_parts_from_the_same_revision(self):
        commit = 'f' * 40
        base = 'https://raw.githubusercontent.com/NYPL-publicdomain/data-and-utilities/' + commit + '/items/'
        a, b = [dict(url=base + f'pd_items_{i}.csv', sha256=str(i) * 64, bytes=400) for i in [1, 2]]
        doc = dict(sourceCommit=commit, sourceEdition='2015-12-30', capturedAt='2026-01-01T00:00:00Z',
                   sources=[a, b], recordCount=7, sourceRows=12, collectionCount=2, compressedBytes=20,
                   expandedBytes=300, sha256='c' * 64)
        self.check('ephemeraatlas/data/status.json', doc, dict(doc, sources=[a]),
                   dict(doc, sources=[a, dict(b, url=b['url'].replace(commit, 'e' * 40))]),
                   dict(doc, sources=[a, dict(b, sha256=a['sha256'])]), dict(doc, recordCount=13),
                   dict(doc, collectionCount=8))

    def test_public_art_inventory_refresh_can_leave_an_older_city_capture(self):
        a = dict(code='Montréal', file='montreal.json', count=22, retrieved='2026-10-01')
        b = dict(code='Surrey', file='surrey.json', count=18, retrieved='2026-11-01')
        doc = dict(groups=[a, b], count=40, retrieved=b['retrieved'])
        self.check('publicartatlas/data/index.json', doc,
                   dict(doc, groups=[dict(a, file=b['file']), dict(b, file=a['file'])]),
                   dict(doc, groups=[dict(a, code=b['code']), b]), dict(doc, count=39),
                   dict(doc, retrieved=a['retrieved']))
