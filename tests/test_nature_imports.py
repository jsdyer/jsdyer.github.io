"""Exercise the nature rules without downloading any source files."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from nature_imports import CHECKS
from import_checks import REGIONS


class NatureImports(unittest.TestCase):
    def test_polar_lows_treat_a_gap_and_a_zero_as_different(self):
        first='2026-12-23T02:00:00Z'
        last='2026-12-23T07:00:00Z'
        start=dict(at=first,sent=[first])
        end=dict(at=last,sent=[])
        doc=dict(status='ok',count=0,checked=last,last_attempt=last,samples=[start,end])
        self.check('warningreplay/data/polar.json',doc,dict(doc,count=False),dict(doc,count=1),
                   dict(doc,samples=[]),dict(doc,samples=[start]),dict(doc,samples=[end,start]),
                   dict(doc,status='rejected'),dict(doc,samples=[dict(start,sent=[last]),end]),
                   dict(doc,samples=[start,start,end]))
        self.assertTrue(CHECKS['warningreplay/data/polar.json'][1](
            dict(doc,status='upstream',last_attempt='2026-12-23T08:00:00Z')))
        from import_checks import check_import
        url='https://coolcode.ca/warningreplay/data/polar.json'
        failed=dict(doc,status='rejected',samples=[],checked=None,count=None)
        self.check('warningreplay/data/polar.json',failed,dict(failed,count=0),dict(failed,status='ok'))
        self.assertIn('unknown',check_import('warningreplay',url,failed)[0])
        self.assertEqual(check_import('warningreplay',url,doc),[])

    def check(self, path, good, *bad):
        validate = CHECKS[path][1]
        self.assertTrue(validate(good))
        for i, broken in enumerate(bad):
            with self.subTest(path=path, change=i):
                try:
                    result = validate(broken)
                except (KeyError, TypeError, ValueError, IndexError):
                    result = False
                self.assertFalse(result)

    def test_ice_preview_and_pdf_must_be_the_same_issued_chart(self):
        root = 'https://www.polarview.aq/images/ilp/products/22_CIS/'
        def chart(day):
            key = day.replace('-', '')
            url = root + f'2213_CanadaEastCoast_Conc/{key}/WIS57CT_{key}'
            return dict(id=key, date=day, image=url + '.ql.jpg', pdf=url + '.pdf')
        first, last = chart('2026-03-09'), chart('2026-12-07')
        doc = dict(charts=[first, last], first=first['date'], latest=last['date'], count=2, retrieved='2026-12-10')
        archive = root + '2215_CanadaEastCoast_SIGRID3/20261207/07122026_CEXPREC.zip'
        self.check('iceweeks/data/index.json', doc, dict(doc, charts=[first, dict(last, pdf=archive)]),
                   dict(doc, charts=[first, dict(last, pdf=first['pdf'])]),
                   dict(doc, latest=first['date']))

    def test_township_samples_may_skip_valid_rows_but_never_select_rejections(self):
        query = ("https://example.org/query?where=GEOGRAPHIC_TOWNSHIP_NAME='A'+AND+GEO+IS+NOT+NULL"
                 "+AND+DEPTH_M+%3E+0&orderByFields=WELL_ID&resultRecordCount=60")
        town = dict(township='A', query_url=query, candidates=60, selected=2, selected_ids=['12345', '12346'])
        doc = dict(coverage=[town], rejected=[dict(township='A', rejected='12347')], count=2)
        self.check('welllayers/data/ontario-status.json', doc,
                   dict(doc, coverage=[dict(town, township='B')], rejected=[]),
                   dict(doc, coverage=[dict(town, candidates=2)]),
                   dict(doc, coverage=[{k:v for k,v in town.items() if k!='selected_ids'}]),
                   dict(doc, coverage=[dict(town,selected_ids=['12346','12345'])]),
                   dict(doc, coverage=[dict(town, selected_ids=['12345', '12347'])]),
                   dict(doc, coverage=[dict(town, selected_ids=['12345', '12345'])]))

    def test_lake_profiles_keep_surface_and_partial_readings(self):
        a, b = ['2024-05-11', 0, 1.2, None, 'Meter'], ['2024-06-01', 0.5, None, 7.5, 'Meter']
        site = dict(code='SITE_SD', lat=44.6, lon=-63.6, values=[a, b])
        doc = dict(stations=[site], count=2, start=a[0], end=b[0])
        self.check('lakeprofiles/data/profiles.json', doc, dict(doc, end=a[0]),
                   dict(doc, stations=[dict(site, values=[b, a])]),
                   dict(doc, stations=[dict(site, values=[a, [b[0], -1, 2, 3, 'Meter']])]),
                   dict(doc, stations=[dict(site, values=[a, [b[0], 1, None, None, 'Meter']])]),
                   dict(doc, count=4, stations=[site, site]))

    def test_ocean_aggregated_intervals_differ_from_full_resolution_rows(self):
        base = 'https://dap.oceannetworks.ca/erddap/tabledap/scalar_123'
        raw = base + '.csv?time,oxygen_corrected,Temperature&time%3E=2025-02-28T00:00:00Z&time%3C2025-03-01T00:00:00Z'
        a = ['2025-02-28T00:00:00Z', [2.1, None]]
        b = ['2025-02-28T00:05:00Z', [None, 281]]
        def case(**changes):
            s = dict(id='scalar_123', source=base + '.html', raw=raw, minutes=5, sourceRows=400,
                     columns=['Corrected dissolved oxygen (mL/L)', 'Water temperature (K)'],
                     start='2025-02-28', end='2025-02-28', rows=[a, b])
            s.update(changes)
            return dict(series=[s])
        self.check('oceanobservatory/data/series.json', case(), case(minutes=0),
                   case(rows=[a, ['2025-02-28T00:04:59Z', b[1]]]),
                   case(rows=[a, [b[0], [2.1, 8]]]), case(raw=raw.replace('scalar_123', 'scalar_456')),
                   case(raw=raw.replace('03-01', '03-02')), case(sourceRows=1))

    def test_capture_file_identity_follows_time_and_fingerprint_as_stations_change(self):
        a = dict(file='captures/20260401T003000Z-aaaaaaaa.json', capturedAt='2026-04-01T00:30:00Z',
                 stationIds=['08MF005'], sha256='a' * 64)
        b = dict(file='captures/20260331T001500Z-bbbbbbbb.json', capturedAt='2026-03-31T00:15:00Z',
                 stationIds=['01EJ001', '08MF005'], sha256='b' * 64)
        self.check('riverpulse/data/index.json', dict(captures=[a, b]), dict(captures=[b, a]),
                   dict(captures=[dict(a, sha256='b' * 64), b]),
                   dict(captures=[dict(a, stationIds=['08MF005', '08MF005']), b]))

    def test_area_breakdown_may_have_fewer_reports_than_usgs_product(self):
        area = dict(area='Town', reports=7, intensity=4.2)
        doc = dict(canada=dict(time='2026-01-01T00:00:01Z'), us=dict(time='2026-01-01T00:00:02Z'),
                   canadaSource='https://example.ca/2026/20260101.0000/index-en.php',
                   usSource='https://earthquake.usgs.gov/earthquakes/eventpage/us123',
                   areaSource='https://earthquake.usgs.gov/product/dyfi/us123/us/1767312000123/cdi_zip.txt',
                   dyfiDate='2026-01-02T00:00:00Z', areas=[area], count=1, reports=10)
        self.check('quakeecho/data/edition.json', doc, dict(doc, reports=6),
                   dict(doc, us=dict(time='2026-01-01T00:02:02Z')),
                   dict(doc, usSource=doc['usSource'] + '4'), dict(doc, dyfiDate='2026-01-03T00:00:00Z'))

    def test_satellite_images_match_gauge_date_and_map_extent(self):
        source = ('https://example.org/wms?LAYERS=MODIS_Terra_CorrectedReflectance_TrueColor'
                  '&TIME=2021-06-01&BBOX=-123,48,-122,49')
        scene = dict(date='2021-06-01', image='2021-06-01.jpg', source=source, sha256='f' * 64)
        doc = dict(gauge='https://example.org/data?STATION_NUMBER=08MF005&datetime=2021-06-01%2F2021-06-02',
                   flow={'2021-06-01': 4000, '2021-06-02': 4100}, bbox='-123,48,-122,49', count=1, scenes=[scene])
        self.check('plumediary/data/edition.json', doc, dict(doc, bbox='-124,48,-122,49'),
                   dict(doc, flow={'2021-06-01': None, '2021-06-02': 4100}),
                   dict(doc, scenes=[dict(scene, source=source.replace('06-01', '06-02'))]))

    def test_mapped_totals_cannot_hide_regional_overcounts(self):
        regions = {k: dict(count=3, mapped=2) for k in REGIONS}
        doc = dict(groups=sorted(regions), regions=regions, source_sha256='c' * 64,
                   firstFiscal='2020-2021', lastFiscal='2021-2022', count=39, mapped=26)
        shifted = dict(regions, BC=dict(count=3, mapped=4), ON=dict(count=3, mapped=0))
        self.check('toxic-ground/data/status.json', doc, dict(doc, regions=shifted),
                   dict(doc, mapped=25), dict(doc, count=40), dict(doc, firstFiscal='2020-2022'))

    def test_warning_archive_allows_new_year_reissues_and_deduplicates_overlap(self):
        a = ['NSWWS_20251231_1200_Y_Ra', 'Yellow', ['Rain'], ['Wales']]
        b = ['NSWWS_20260101_1000_A_Ra', 'Amber', ['Rain'], ['Wales']]
        past = dict(rows=[a, b], source='IO_1', digest='c' * 64)
        current = dict(rows=[b], source='IO_2', digest='d' * 64)
        doc = dict(years={'2025': past, '2026': current}, count=2)
        conflict = dict(current, rows=[[b[0], 'Red', *b[2:]]])
        self.check('warningreplay/data/uk-archive.json', doc, dict(doc, count=3),
                   dict(doc, years={'2025': past, '2026': conflict}), dict(doc, years={'2022': past}))

    def test_gravitational_wave_traces_use_aligned_one_second_crops(self):
        reference = 1126259462.4
        seconds = reference - 1126259447
        def detector(site, fingerprint):
            return dict(site=site, source=f'https://gwosc.org/GW150914/v3/{site[0]}-{site}_GWOSC_4KHZ_R1-1126259447-32.txt.gz',
                        startOffset=round((seconds - 0.75) * 4096) / 4096 - seconds,
                        sha256=fingerprint * 64, trace=[0.5, -0.5] * 2048)
        h, l = detector('H1', 'a'), detector('L1', 'b')
        doc = dict(count=2, referenceGPS=reference, inputSeconds=32, rate=4096, traces=[h, l])
        self.check('sciencearcade/chirproom/data/edition.json', doc, dict(doc, traces=[h, dict(l, source=h['source'])]),
                   dict(doc, traces=[h, dict(l, trace=l['trace'][1:])]),
                   dict(doc, traces=[h, dict(l, startOffset=h['startOffset'] + 1 / 4096)]))
