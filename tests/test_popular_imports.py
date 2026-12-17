"""Offline fixtures for published snapshots and their independent companion files."""
from datetime import date
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import popular_imports as p


def digest(key):
    return sha256(key.encode()).hexdigest()


def stops():
    # In Vancouver the calendar still covers the early UTC hours of July 1.
    rows = [[str(i), str(i+50000), 'Bay at Québec', 49200000, -123000000] for i in range(6000)]
    d = dict(count=len(rows), source=p.TRANS_LINK, source_notice=p.NOTICE, sha256=digest('archive'),
             version='26JUN', checked='2026-07-01T05:00:00Z', through='2026-06-30', stops=rows)
    d['digest'] = p.stop_digest(d)
    return d


def businesses():
    sources, province, editions, population = {}, {}, [], {}
    for pid, (version, kind) in p.POPULATION.items():
        sources[pid] = dict(id=pid, release='2026-01-15', sha256=digest(pid),
                            title='Population estimates, July 1, by '+kind+', '+version+' boundaries')
    checked = '2026-12-15T10:00:00Z'
    periods = [f'{y}-{m}' for y in range(2020, 2027) for m in ('06', '12') if (y,m) != (2026,'12')]
    industries = {str(i):f'Industry {i}' for i in range(1100, 1134)}
    for i, period in enumerate(periods):
        eid, pid = str(33100000+i), str(33101000+i)
        label = ('June ' if period.endswith('06') else 'December ') + period[:4]
        sources[pid] = dict(id=pid, release=period+'-20', sha256=digest(pid),
                            title='Canadian Business Counts, without employees, '+label)
        areas = {area:{'1':200, **dict.fromkeys(industries, 2)} for area in p.PROVINCES}
        province[eid] = dict(product=pid, period=period, areas=areas)
        editions.append(dict(id=eid, period=period, label=label, industries=industries.copy(),
                             benchmark_codes=['1100'] if period >= '2022-12' else [],
                             title='Canadian Business Counts, with employees, census metropolitan areas '
                                   'and census subdivisions, '+label))
    # Real July counts can be zero. The newest employer edition has no
    # corresponding July population yet.
    regions = sorted(p.PROVINCES)
    for year in range(2020, 2026):
        version = '2016' if year < 2022 else '2021'
        values = {version+'A0005'+regions[i % 13]+f'{i:05}':i for i in range(4900)}
        values.update({version+'S0503'+f'{i:03}':1000+i for i in range(35)})
        population[str(year)] = values
    d = dict(schema=1, checked=checked, sources=sources, province=province, population=population,
             count=6*4935+13*13*34)
    return d, dict(context_checked=checked, editions=editions,
                   benchmark_urls={'1100':'https://coolcode.ca/businessbench/records/1100/#by-revenue'})


def customs():
    checked = '2026-12-15T10:00:00Z'
    receipts = {str(y):dict(year=y, source=p.CIMT.format(y), all_value=3200, excluded_value=200,
                            pairs=3, product_count=2, all_products=3, rows=dict(hs2=12,hs6=24,hs10=26),
                            sha256=digest('raw'+str(y)), saved_sha256=digest('saved'+str(y)))
                for y in range(2022,2026)}
    # The union contains an extra product because the annual sets differ.
    status = dict(checked_at=checked, classification='HS2022', observation_count=12,
                  product_count=3, years=receipts)
    index = dict(checked_at=checked, years={k:{'BR':'Brazil','CN':'China'} for k in receipts},
                 products={'090111':['Coffee','',''], '090112':['Decaf','',''], '847130':['Computers','','']},
                 files={k:digest(k) for k in ('0901','8471')}, examples=[['090111','BR','Coffee']])
    status['index_sha256'] = p.origin_digest(index)
    return status, index


class PopularImportTests(unittest.TestCase):
    def test_admin_routes_only_reviewed_files_and_returns_static_warnings(self):
        from import_checks import check_import, import_rule
        from index_checks import rule
        base = 'https://coolcode.ca/'
        for path, spec in p.CHECKS.items():
            tool = path.split('/')[0]
            self.assertEqual(import_rule(tool, base+path), spec)
            self.assertIsNone(import_rule('other', base+path))
            companion = rule(tool, base+path)
            if path in p.COMPANIONS:
                target, label, validator = p.COMPANIONS[path]
                self.assertEqual(companion, (base+target, label, validator))
            else:
                self.assertIsNone(companion)
        d, _ = customs()
        d['years']['2023']['source'] = 'untrusted input'
        self.assertEqual(check_import('importtrail', base+p.ORIGINS, d),
                         ['Check '+p.CHECKS[p.ORIGINS][0]])

    def test_boarding_calendar_and_snapshot_integrity(self):
        d = stops()
        day = date(2026,6,30)
        self.assertTrue(p.boarding_stops(d, day))
        self.assertFalse(p.boarding_stops(d, date(2026,7,1)))
        self.assertFalse(p.boarding_stops(dict(d, source_notice=''), day))
        d['stops'][0][2] = 'Another name'
        self.assertFalse(p.boarding_stops(d, day))
        # Recomputing a digest cannot legitimize duplicated IDs, swapped
        # axes, decimal degrees or a missing leading zero in a stop code.
        for pos, value in [(0,'1'), (1,'50001'), (1,'5000'), (3,49.2), (4,49200000)]:
            with self.subTest(pos=pos, value=value):
                old = d['stops'][0][pos]
                d['stops'][0][pos] = value
                d['digest'] = p.stop_digest(d)
                self.assertFalse(p.boarding_stops(d, day))
                d['stops'][0][pos] = old

    def test_population_vintage_and_wrong_scope(self):
        d, index = businesses()
        self.assertTrue(p.business_context(d))
        self.assertTrue(p.context_editions(d,index))
        self.assertFalse(p.business_context(dict(d, count=d['count']+1)))
        row = d['population']['2022']
        row['2016A00051000000'] = row.pop('2021A00051000000')
        self.assertFalse(p.business_context(d))
        row['2021A00051000000'] = row.pop('2016A00051000000')
        row['2021A00051049999'] = row.pop('2021A00051000000')
        self.assertFalse(p.business_context(d))
        row['2021A00051000000'] = row.pop('2021A00051049999')
        row['2021A00051049999'] = row.pop('2021S0503001')
        self.assertFalse(p.business_context(d))

    def test_independent_business_totals_and_releases(self):
        d, index = businesses()
        pair = d['province']['33100000']
        cells = pair['areas']['35']
        cells['1'] = 65  # Every industry fits alone, their combined total does not.
        self.assertFalse(p.business_context(d))
        cells['1'] = 200
        cells['9988'] = cells.pop('1100')
        self.assertTrue(p.business_context(d))
        self.assertFalse(p.context_editions(d,index))
        cells['1100'] = cells.pop('9988')
        d['sources'][pair['product']]['title'] = index['editions'][0]['title']
        self.assertFalse(p.business_context(d))
        self.assertFalse(p.context_editions(d,dict(index, context_checked='2026-12-14T00:00:00Z')))
        index['editions'][0]['benchmark_codes'] = ['1100']
        self.assertFalse(p.context_editions(d,index))
        index['editions'][0]['benchmark_codes'] = []
        index['editions'][-2]['industries']['1100'] = 'Changed definition'
        self.assertFalse(p.context_editions(d,index))

    def test_receipts_reject_missing_year_and_count_swaps(self):
        d, index = customs()
        self.assertTrue(p.origin_status(d))
        self.assertTrue(p.origin_index(d,index))
        for key, value in [('classification','HS2017'), ('observation_count',11), ('product_count',9)]:
            self.assertFalse(p.origin_status(dict(d, **{key:value})))
        row = d['years']['2023']
        for key, value in [('source',p.CIMT.format(2022)), ('excluded_value',3200),
                           ('rows',dict(hs2=24,hs6=12,hs10=26)), ('saved_sha256','bad')]:
            with self.subTest(field=key):
                d['years']['2023'] = {**row, key:value}
                self.assertFalse(p.origin_status(d))
        d['years'].pop('2023')
        self.assertFalse(p.origin_status(dict(d, observation_count=9)))
        self.assertFalse(p.origin_index(d,index))

    def test_customs_index_detects_a_valid_looking_substitution(self):
        d, index = customs()
        # A changed label leaves every year, product and heading intact.
        index['products']['090111'][0] = 'Other coffee'
        self.assertFalse(p.origin_index(d,index))
        d['index_sha256'] = p.origin_digest(index)
        self.assertTrue(p.origin_index(d,index))
        self.assertFalse(p.origin_status(dict(d, index_sha256='bad')))

    def test_customs_index_retains_leading_zeros_and_country_scope(self):
        d, index = customs()

        def reject(changed):
            # Even an internally consistent digest cannot override bad keys.
            self.assertFalse(p.origin_index(dict(d, index_sha256=p.origin_digest(changed)), changed))

        reject(dict(index, checked_at='2026-12-14T10:00:00Z'))
        reject(dict(index, examples=[['090111','ZZ','Coffee']]))
        index['files']['901'] = index['files'].pop('0901')
        reject(index)
        index['files']['0901'] = index['files'].pop('901')
        index['years']['2022'].pop('CN')
        reject(index)
        index['years']['2022']['CN'] = 'China'
        index['products']['90111'] = index['products'].pop('090111')
        reject(index)
