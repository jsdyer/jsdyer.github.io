"""Exercise each new import rule without relying on the network or sibling repositories."""
from copy import deepcopy
import json
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import expansion_imports as e

STAMP = '2026-12-17T12:00:00Z'
DAY = STAMP[:10]
HASH = 'a' * 64


class ExpansionTests(unittest.TestCase):
    def test_latest_pair_is_not_first_pair_or_changed_value_with_same_counts(self):
        changes = [dict(id='a', name='Honey', x=34, y=30)]
        pair = dict(drawer='honey', period='2025-01', observed=STAMP, saved=STAMP, records=changes,
                    first='b'*64, last='c'*64)
        feed = dict(checked=STAMP, pairs=[pair])
        fingerprint = sha256((json.dumps(feed, separators=(',', ':'))+'\n').encode()).hexdigest()
        info = dict(editions=3, changed=0, adjacent=dict(changed=1), first=HASH, previous=pair['first'], last=pair['last'])
        index = dict(latest_hash=fingerprint, checked=STAMP, latest_changes=1,
                     drawers={'honey': dict(periods={'2025-01':info})})
        self.assertTrue(e.recent_figures(feed, index))
        info['previous'] = HASH
        self.assertFalse(e.recent_figures(feed, index))
        info['previous'] = pair['first']
        changes[0]['y'] = 31
        self.assertFalse(e.recent_figures(feed, index))

    def test_inscription_shared_between_countries_counts_once(self):
        rows = [dict(id=str(i), year=1977+i, countries=['Canada','United States'], name='Québec', kind=kind)
                for i,kind in enumerate(['Cultural','Mixed','Natural'],1)]
        d = dict(checked=DAY, count=3, digest=e.fingerprint(rows), sites=rows,
                 source='https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/exports/json')
        self.assertTrue(e.heritage(d))
        rows[0]['year'] = 1976
        d['digest'] = e.fingerprint(rows)
        self.assertFalse(e.heritage(d))
        rows[0]['year'] = 1978
        rows[1]['id'] = '1'
        d['digest'] = e.fingerprint(rows)
        with self.assertRaises(ValueError):
            e.heritage(d)

    def test_bike_duplicates_are_labels_not_stations(self):
        report = dict(count=100, paired=95, same=3, excluded=1, unknown=1, repeated_names=79, outside_year=2,
                      files={'rides.csv':102}, year='2025', first='2025-01-01', last='2025-12-31',
                      url='https://opendata.toronto.ca/data/bikeshare-ridership-2025.zip',
                      morning=[6,10], evening=[16,20], hashes=[HASH], names={'45':['Park'], '46':['Park']})
        docks = dict(checked=STAMP, stations={'45':['a'*32,'Park'], '46':['b'*32,'Park']})
        d = dict(schema=1, count=100, checked_at=STAMP, years={'2025':report}, examples=[45], start=45, docks=docks)
        self.assertTrue(e.journeys(d))
        for key, value in [('outside_year',0), ('paired',96), ('evening',[9,11]), ('first','2024-12-31')]:
            with self.subTest(field=key):
                self.assertFalse(e.journeys(dict(d, years={'2025':{**report,key:value}})))
        docks['stations']['46'][0] = 'a'*32
        with self.assertRaises(ValueError):
            e.journeys(d)

    def test_pellet_subset_is_not_all_samples(self):
        groups = {k:1 for k in ('Ocean Sediment','Ocean Subsurface','Ocean Surface','Beach','Nurdle Patrol')}
        d = dict(schema=1, source='https://services2.arcgis.com/x/Hub_Microplastics_Replace/FeatureServer/0',
                 doi='https://doi.org/10.25921/v8gj-k896', sha256=HASH, count=5, groups=groups, methods=2,
                 zeros=0, accessions=3, canadian_pellets=1, first='1972-04-20', last=DAY, edition=DAY, checked=DAY)
        self.assertTrue(e.plastics(d))
        self.assertFalse(e.plastics(dict(d, canadian_pellets=2)))
        self.assertFalse(e.plastics(dict(d, last='2027-01-01')))

    def test_water_repeated_results_and_dictionary_order(self):
        row = dict(sheet='Raw', rows=3, blank=0, otherType=1, otherTest=0, noHistory=0, kept=2, repeated=0)
        source = dict(url='https://files.ontario.ca/2022.zip', sha256=HASH, files=[
            dict(row, file='Test Results 2022.xlsx'),
            dict(row, file='Test Results Microcystin 2022.xlsx', kept=0, repeated=2)])
        d = dict(schema=1, checked=DAY, start=2022, end=2022, years={'2022':source}, systems=1, count=2,
                 sites={'260090363':['Toronto',2,'Toronto']}, hashes={'63':HASH}, types=e.SAMPLES,
                 parameters=[[name,unit,'Definition'] for name,unit in e.SUBSTANCES])
        self.assertTrue(e.water(d))
        self.assertFalse(e.water(dict(d, hashes={'64':HASH})))
        self.assertFalse(e.water(dict(d, parameters=d['parameters'][::-1])))
        source['files'][1].update(kept=2, repeated=0)
        self.assertFalse(e.water(d))

    def test_library_years_missing_cells_and_replaced_codes(self):
        branches = {'A':dict(physical=True, hub=False, name='Old', rows=[[2024,1,0]], successor='B'),
                    'B':dict(physical=True, hub=True, name='New', rows=[[2025,3,4]], earlier='A')}
        sources = {k:dict(metadata=STAMP, sha256=HASH, url='https://ckan0.cf.opendata.inter.prod-toronto.ca/'+k)
                   for k in ('directory','visits','loans')}
        d = dict(schema=1, retrieved=DAY, sources=sources, branches=branches, count=2, physical=1,
                 other={'VIR':[[2024,None,10]], 'BKONE':[[2024,4,3]]}, totals={'visits':[3,8],'loans':[4,17]})
        self.assertTrue(e.library(d))
        branches['B']['earlier']='B'
        self.assertFalse(e.library(d))
        branches['B']['earlier']='A'
        d['other']['VIR'][0][1] = 0
        self.assertFalse(e.library(d))

    def test_calendar_quarters_and_official_number(self):
        rows = []
        for i in range(4):
            pc = '2025-000'+str(i+1)
            url = 'https://orders-in-council.canada.ca/attachment.php?attach=123&lang=en&pc-number='+pc
            rows.append(dict(id=pc, date=f'2025-{i*3+1:02}-01', title='Appointment', source_url=url))
        def doc():
            return dict(records=rows, checked=DAY, count=4, quarters={'2025':[1,1,1,1]},
                        digest=e.fingerprint([dict(sorted(r.items())) for r in rows]))
        self.assertTrue(e.calendar(doc()))
        rows[0]['date'] = '2025-04-01'
        self.assertFalse(e.calendar(doc()))
        rows[0]['date'] = '2025-01-01'
        rows[0]['source_url'] = rows[1]['source_url']
        self.assertFalse(e.calendar(doc()))

    def test_wage_agreement_overlaps_periods_and_links_valid_expiry(self):
        record = dict(id='12345-02', industry='Utilities', employer='Town', employees=510, months=36, cola=False,
                      annual=2.5, increases=[2.5,None,None], settled='2026-02-28', start='2025-01-01',
                      expires='2027-12-31', previous=dict(id='12345-01',expires='2024-12-31'), source=e.MONTH)
        coverage = {m+' 2026':[0,0] for m in e.MONTHS}
        coverage.update({'Q'+str(q)+' 2026':[0,0] for q in range(1,5)})
        coverage['February 2026'] = coverage['Q1 2026'] = [1,510]
        years = {str(y):dict(agreements=1,employees=510,annual=2.5,firstYear=2.5) for y in range(2017,2027)}
        sources = {k:'https://www.canada.ca/wages/'+k+'.html' for k in (e.MONTH,e.QUARTER,'terms','expiry')}
        sources['cpi'] = 'https://coolcode.ca/wagewindow/data/cpi.json'
        d = dict(asOf='2026-12-31', sources=sources, records=[record], coverage=coverage,
                 industries={'All industries':deepcopy(years),'Utilities':years}, cpi={'2025-02':163,'2026-02':166})
        self.assertTrue(e.settlements(d))
        years['2018']['employees'] += 1
        self.assertFalse(e.settlements(d))
        years['2018']['employees'] -= 1
        record['previous']['expires']='2024-12-29'
        self.assertFalse(e.settlements(d))

    def test_format_swap_can_keep_the_same_checkout_total(self):
        item = dict(id='pi', title='Life of Pi', author='Yann Martel')
        groups = [dict(format='BOOK',months={'2020-01':n}) for n in (3,2)]
        raw = dict(checked_at=STAMP, books=[dict(item, groups=groups, checkouts=5)])
        cells = [5,None,None,None]
        table = dict(schema=1, checked=STAMP, formats=e.FORMATS, books=[dict(item, months={'2020-01':cells})])
        self.assertTrue(e.checkouts(table, raw))
        cells[1]=0
        self.assertFalse(e.shelf(table))
        cells[0],cells[1] = None,5
        self.assertTrue(e.shelf(table))
        self.assertFalse(e.checkouts(table, raw))

    def test_alberta_findings_share_dates_and_missing_capacity_stays_unknown(self):
        key = 'ab-'+'4'*32
        rows = [['2026-05-15','Inspection',finding,'',''] for finding in ('B','A')]
        row = dict(id=key, source='ab', province='AB', name='Centre', address='1 Street', ab_history=rows,
                   capacity=None, ab_prior=30)
        info = dict(start='2025-04-01', end='2026-09-30', baseline='2025-12-31', shared_ids=1, comparable=1,
                    capacity_changes=0, program_dates=1, finding_rows=2, undated_rows=0,
                    sha256=e.fingerprint([[key,'Centre','1 Street',None,30,rows]]))
        source = dict(id='ab', record_count=1, checked_at=STAMP)
        status = dict(checked_at=STAMP, record_count=1, sources=[source])
        directory = dict(checked_at=STAMP, facilities=[row], sources=[dict(source,inspections=info)])
        self.assertTrue(e.alberta(status,directory))
        info['program_dates'] = 2
        self.assertFalse(e.alberta(status,directory))
        info['program_dates'] = 1
        row['address'] = 'Other'
        self.assertFalse(e.alberta(status,directory))

    def test_ircc_visa_subtotal_excludes_other_programs(self):
        counts = {'visitor-outside-canada':60,'supervisa':40,'study':20,'work':10}
        index = dict(checkedAt=STAMP, programs=dict.fromkeys(counts, 'Label'))
        snapshot = dict(asOf='2025-09-30', trvTotal=100, counts=counts,
            source='https://www.canada.ca/en/immigration-refugees-citizenship/corporate/transparency/committees/report.html')
        self.assertTrue(e.inventory(index,[snapshot]))
        self.assertFalse(e.inventory(index,[dict(snapshot,trvTotal=sum(counts.values()))]))
        self.assertFalse(e.inventory(index,[dict(snapshot,asOf='2027-01-01')]))
        with self.assertRaises(ValueError):
            e.inventory(index,[snapshot,snapshot])

    def test_financial_archive_matches_profiles_without_counting_aliases(self):
        template = 'https://open.canada.ca/data/en/dataset/3f9e1080-4a08-4c0f-ace7-1b94a1af'
        years = [dict(year=y, source=template+str(y), checked_at=STAMP, matched=4, records=3,
                      recovered_descriptors=2, invalid_means_excluded=1) for y in (2024,2023)]
        status = dict(year=2024, rent_history=years, cohorts_by_area={'00':1}, industry_count=1, regional_cohorts=1)
        row = dict(code='12345', aliases=['123450'], name='Company',
                   areas={'00':dict(n=8, profit=-500, rent=0, grades=['A','B'])})
        rent = dict(rows=[row], editions=deepcopy(years), geos={'00':'Canada'})
        self.assertTrue(e.finances(status,rent))
        rent['editions'][1]['matched']=3
        self.assertFalse(e.finances(status,rent))
        years[1]['matched']=3
        self.assertFalse(e.finances(status,rent))
        years[1]['matched']=rent['editions'][1]['matched']=4
        row['aliases'].append('12345')
        with self.assertRaises(ValueError):
            e.finances(status,rent)

    def test_relocation_notice_is_not_a_reported_closure(self):
        source = 'https://example.org/notice'
        report = dict(bank='abc', closed=1, moved=0, fromDate='2024-11-01', through='2025-10-31', url=source)
        row = dict(report='annual', kind='closed', city='Halifax', province='NS', address='10 Main Street')
        notice = dict(bank='abc', kind='move', city='Halifax', province='NS', address='15 Main Street',
                      destination='11 Main Street', issued='2025-02-01', plan='2025-06-01', reference=source)
        d = dict(reviewed=DAY, banks={'abc':dict(name='Bank ABC')}, reports={'annual':report},
                 records=[row], notices=[notice])
        register = [dict(group='Banks', name='Bank ABC'),dict(group='Trust Companies', name='Bank ABC')]
        self.assertTrue(e.branches(d))
        self.assertTrue(e.institutions(d,register))
        self.assertFalse(e.institutions(d,[*register,register[0]]))
        self.assertFalse(e.branches(dict(d,records=[dict(row,effective='2025-03-01',reference=source)])))
        notice['address']='10 Main Street.'
        self.assertFalse(e.branches(d))

    def test_import_rules_scope_and_errors(self):
        import import_checks
        import index_checks
        for path in e.CHECKS:
            slug = path.split('/')[0]
            url = 'https://coolcode.ca/'+path
            self.assertTrue(import_checks.check_import(slug,url,{}))
            self.assertFalse(import_checks.import_rule('unrelated',url))
        for path, (target, label, check) in e.COMPANIONS.items():
            slug = path.split('/')[0]
            url = 'https://coolcode.ca/'+path
            self.assertEqual(index_checks.rule(slug,url), ('https://coolcode.ca/'+target,label,check))
            self.assertFalse(index_checks.rule('unrelated',url))
