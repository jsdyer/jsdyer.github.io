"""Same-size edits that break relationships inside reviewed snapshots."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from curated_imports import CHECKS
from import_checks import REGIONS


HASH = 'a' * 64
STAMP = '2026-01-01T01:00:00Z'


class CuratedImports(unittest.TestCase):
    def check(self, tool, doc, expected=True):
        paths = [p for p in CHECKS if p == tool or p.split('/')[0] == tool]
        self.assertEqual(len(paths), 1)
        try:
            actual = CHECKS[paths[0]][1](doc)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            actual = False
        self.assertEqual(actual, expected, tool)

    def test_election_valid_votes_and_rejections(self):
        districts = {str(i): dict(electors=150, valid=97, rejected=3, turnout=66.7,
                                  candidates=[['A', 'x', 77], ['B', 'y', 20]]) for i in range(10001, 10344)}
        d = dict(election='2025-04-28', districts=districts,
                 sources=[dict(url=f'https://example.test/table_tableau{x}.csv', sha256=HASH) for x in [11, 12]])
        self.check('civiclookup', d)
        districts['10001']['rejected'] = 0
        self.check('civiclookup', d, False)
        districts['10001']['rejected'] = 3
        districts['10002']['candidates'][0][2] += 1
        self.check('civiclookup', d, False)

    def test_web_history_missing_mobile_and_swapped_percentiles(self):
        day = '2026-01-01'
        row = [[0, 2, 3, 5, 8], None]
        d = dict(cutoff=day, metrics=dict(bytesTotal=dict(fields=['p10', 'p25', 'p50', 'p75', 'p90'], rows={day: row})))
        self.check('webhistory', d)
        row[0][1] = 4
        self.check('webhistory', d, False)
        row[0][1] = 2
        row[1] = [2, 3]
        self.check('webhistory', d, False)

    def test_seasons_source_totals_and_order(self):
        sources = [{'name': name, 'sha256': HASH, 'count': n, 'from': '2000-04-01', 'to': '2025-06-02'}
                   for name, n in [('FrogWatch', 6), ('IceWatch', 6), ('PlantWatch', 12)]]
        rows = [dict(kind=k, name='Sample', regions={'AB': [[2024, 6, 130, 126, 131.5]]})
                for k in ('frog', 'ice', 'bloom', 'mid')]
        d = dict(minimum=5, sources=sources, regions=dict.fromkeys(REGIONS), series=rows)
        self.check('springclock', d)
        rows[0]['regions']['AB'][0][1] = 5
        rows[1]['regions']['AB'][0][1] = 7
        self.check('springclock', d, False)
        rows[0]['regions']['AB'][0][1] = rows[1]['regions']['AB'][0][1] = 6
        rows[3]['regions']['AB'][0][2] = 150
        self.check('springclock', d, False)

    def test_tariff_calculator_must_use_correct_site_visit_fee(self):
        final = dict(market='a', order='2026-1', access=[['band', '3.00']], capacity='4.00', install=['5.00', '6.00'])
        rows = []
        for i, (kind, band) in enumerate([('Fibre access', 'band'), ('Capacity billing', 'Capacity-based billing'),
                                          ('Service charge', 'Install or move without a site visit'),
                                          ('Service charge', 'Install or move with a site visit')], 3):
            amount = f'${i}.00 CAD'
            fields = {'Provider': 'A', 'Market': 'BC', 'Charge type': kind, 'Amount': amount, 'Order': 'CRTC 2026-1',
                      'Order appendix date': '2026-01-01', 'Order status': 'Final'}
            rows.append(dict(market='a', compare=f'a:{kind}:{band}', a='A', b=kind, c='BC', date='2026-01-01',
                             highlight=amount, fields=fields))
        d = dict(final=[final], records=rows)
        self.check('tariffxray', d)
        final['install'].reverse()
        self.check('tariffxray', d, False)

    def test_museum_provider_ids_and_public_domain(self):
        for name in ('collection', 'mac'):
            path = f'arttimeline/data/{name}.json'
            row = dict(provider='mac', id='x', key='mac:x', title='Study', start=None, end=None)
            self.check(path, dict(records=[row]))
            self.check(path, dict(records=[dict(row, provider='aic')]), False)
        path = 'arttimeline/data/colours.json'
        row = dict(id=1, is_public_domain=True, image_id='a', color=dict(h=123, s=40, l=80))
        d = dict(sha256=HASH, records=[row, dict(row, id=2)])
        self.check(path, d)
        row['is_public_domain'] = False
        self.check(path, d, False)

    def test_barcode_preserves_normalization(self):
        r = dict(sha256=HASH, raw=dict(code='0069000019832', product=dict(code='0069000019832')),
                 sourceUrl='https://example.test/product/069000019832?x=y')
        self.check('maplelabel/labelcompare/data/examples.json', dict(records=[r]))
        r['raw']['product']['code'] = '0069000019833'
        self.check('maplelabel/labelcompare/data/examples.json', dict(records=[r]), False)

    def test_disclosure_cites_source_local_to_case(self):
        cases = [dict(slug=s, related=[other], sources=[dict(id=s)], timeline=[dict(source=s)],
                      finding=dict(source=s), outcome=dict(source=s), limits=dict(source=s))
                 for s, other in [('a', 'b'), ('b', 'a')]]
        d = dict(cases=cases, featured=dict(case='a'))
        self.check('disclosureatlas', d)
        cases[0]['finding']['source'] = 'b'
        self.check('disclosureatlas', d, False)

    def test_archived_link_and_redirect_chain(self):
        r = dict(id='a', url='a', checked={'requested': 'a', 'hops': [{'from': 'a', 'to': 'b'}], 'final': 'b'},
                 captures=[dict(date='20200101000000', archive='https://web.archive.org/web/20200101000000/a',
                                original='a', source='https://archive.org/?url=a')])
        d = dict(date='2024-01-01', cases=[r])
        self.check('ghostlinks', d)
        r['checked']['final'] = 'c'
        self.check('ghostlinks', d, False)
        r['checked']['final'] = 'b'
        r['captures'][0]['original'] = 'b'
        self.check('ghostlinks', d, False)

    def test_station_query_and_unique_ids(self):
        query = dict(url='https://example.test/?limit=2&countrycode=CA', query=dict(limit=2, countrycode='CA'), returned=2)
        d = dict(queries=[query], stations=[dict(stationuuid='a'), dict(stationuuid='b')])
        self.check('streamatlas', d)
        query['query']['countrycode'] = 'US'
        self.check('streamatlas', d, False)

    def test_film_source_id(self):
        row = dict(id='x', source='https://archive.org/details/x', checkedAt=STAMP, groups=['group'])
        d = dict(records=[row], checkedAt=STAMP)
        self.check('mediaechoes', d)
        row['id'] = 'y'
        self.check('mediaechoes', d, False)

    def test_album_disc_positions(self):
        media = [{'position': i, 'track-count': 7} for i in [1, 2]]
        d = dict(releases=[{'id': 'x', 'release-group': dict(id='y'), 'media': media}])
        self.check('formatshift', d)
        media[1]['position'] = 1
        self.check('formatshift', d, False)

    def test_market_cross_year_sunday_closure(self):
        m = dict(city='X', name='Y', opens='09:00', closes='12:00', weekday=0, start='2026-12-20',
                 end='2027-01-10', exceptions=['2026-12-27'])
        self.check('marketweekend', dict(markets=[m]))
        m['exceptions'] = ['2026-12-28']
        self.check('marketweekend', dict(markets=[m]), False)

    def test_radar_geographic_bounds(self):
        r = dict(id='river', bounds=[-97.8, 49.1, -97.5, 49.5], places={'City': [-97.7, 49.3]},
                 dates=[STAMP, '2026-02-02T00:00:00Z'], granule='NASADEM_HGT_n49w098', width=120, height=120)
        self.check('radarscenes', dict(studies=[r]))
        r['granule'] = 'NASADEM_HGT_n49w097'
        self.check('radarscenes', dict(studies=[r]), False)

    def test_multi_year_sheet(self):
        r = dict(scale=25000, year='1959-60', id='HTDP25K040P07e_1960TIFF', sheet='040P07E')
        self.check('mapeditions', dict(records=[r]))
        r['scale'] = 63360
        self.check('mapeditions', dict(records=[r]), False)

    def test_annual_workplace_revisions(self):
        d = {str(y): dict(asOf=f'{y+1}-01-31', url=str(y), years={str(i): [y] * 7 for i in range(y-4, y+1)})
             for y in [2021, 2024]}
        self.check('workplacesafety', d)
        d['2024']['years']['2021'].pop()
        self.check('workplacesafety', d, False)

    def test_sky_radius_units(self):
        c = dict(ra=123, dec=-45, width_arcsec=3000, height_arcsec=4000, pixscale=1.25, radius=2500/3600)
        self.check('platesolvelab', dict(calibration=c))
        c['radius'] *= 2
        self.check('platesolvelab', dict(calibration=c), False)

    def test_case_month_only_event_cannot_postdate_review(self):
        case = dict(id='a', reviewed='2026-10-22', events=[dict(date='2026-09'), dict(date='2026-10-01')])
        d = dict(reviewed='2026-12-01', cases=[case])
        self.check('scamtrace', d)
        case['events'][1]['date'] = '2026-11'
        self.check('scamtrace', d, False)
