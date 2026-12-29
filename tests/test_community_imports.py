"""Exercise published status checks and secondary files without network access."""
from pathlib import Path
import hashlib
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from community_imports import CHECKS, COMPANIONS
from import_checks import REGIONS

NOW = '2026-12-16T03:00:00Z'
PREV = '2026-12-15T03:00:00Z'
SHA = 'f' * 64


class CommunityImports(unittest.TestCase):
    def check(self, path, doc, *bad, status=None):
        if status is None:
            check = CHECKS[path][1]
        else:
            def check(payload):
                return COMPANIONS[path][2](status, payload)
        self.assertTrue(check(doc), path)
        for n, candidate in enumerate(bad):
            with self.subTest(path=path, change=n):
                try:
                    result = check(candidate)
                except (KeyError, TypeError, ValueError, IndexError):
                    result = False
                self.assertFalse(result)

    def test_destinations_require_distinct_identifiers_and_complete_reviews(self):
        row = dict(code='JP', source='https://travel.gc.ca/destinations/japan', section_sha256=SHA,
                   passport='Document rules', visit='Visit rules')
        d = dict(count=1, profiles=[row])
        self.check('tripbrief/data/entry-requirements.json', d, dict(d, count=2),
                   dict(d, count=2, profiles=[row, dict(row, code='FR')]), dict(d, profiles=[dict(row, visit=' ')]))

    def test_schedules_can_begin_after_collection(self):
        d = dict(start='2026-12-18', through='2026-12-20', retrieved=NOW, sha256=SHA,
                 stops=2, trips=8, routes=2, stop_times=16)
        self.check('halifaxnext/status.json', d, dict(d, trips=9), dict(d, through='2026-12-17'))

    def test_source_tables(self):
        row = dict(table='11100222', latest_reference_year='2024')
        d = dict(profile_count=5, checked_at=NOW, sources=[row])
        self.check('movebench/data/status.json', d, dict(d, sources=[row, row]),
                   dict(d, sources=[dict(row, latest_reference_year='2035')]))

    def test_rankings_may_have_fewer_dates_than_topics(self):
        d = dict(archive_earliest='2026-12-09', archive_latest='2026-12-15', report_date='2026-12-15',
                 checked_at=NOW, archived_country_days=4, archived_days=7, country_days=2)
        self.check('canadapulse/data/status.json', d, dict(d, archived_days=8), dict(d, country_days=5))

    def test_eligible_aircraft_are_a_subset_of_export(self):
        d = dict(records=2, aircraft_rows=3, source_modified_at=PREV, checked_at=NOW, sha256=SHA,
                 source='https://example.org/CCARCS-RIACC/download/ccarcsdb.zip')
        self.check('planehere/registration/data/status.json', d, dict(d, records=4), dict(d, sha256='x' * 64))

    def test_airport_reporting_includes_zero_but_not_suppression(self):
        path = 'planehere/airport-traffic/data/status.json'
        d = dict(first='2019-01', latest='2019-02', checked_at=NOW, airports=1, reporting=1,
                 source='https://example.org/table?pid=2310029601')
        self.check(path, d, dict(d, reporting=2), dict(d, first='2019-02'))
        airport = dict(id='Y', vectors=['v1', 'v2', 'v3'], values=[[None, 10, None], [0, 0, 0]])
        series = dict(airports=[airport], months=['2019-01', '2019-02'], source=d['source'], checked_at=NOW)
        self.check(path, series, dict(series, airports=[dict(airport, values=[[21, 10, 10], [0, 0, 0]])]),
                   dict(series, airports=[dict(airport, values=[[20, 10, 10], [None, 0, 0]])]),
                   dict(series, months=['2019-01', '2019-01', '2019-02']), status=d)

    def test_article_windows(self):
        d = dict(articles=2, records=7, latest_revision_at=PREV, checked_at=NOW, coverage_gaps=1)
        self.check('civicrevision/data/status.json', d, dict(d, coverage_gaps=3),
                   dict(d, latest_revision_at='2028-01-01T00:00:00Z'))

    def test_provider_mismatch_with_identical_total(self):
        source = dict(id='archive', items=2, state='ok', checked_at=PREV)
        row = dict(id='A', source_id='archive', download_kind='torrent', checked_at=NOW, metadata_checked_at=PREV,
                   availability='available', file_count=2, infohash='0' * 40)
        other = dict(row, id='B', availability='unverified', infohash=None)
        d = dict(sources=[source], items=[row, other], checked_at=PREV)
        self.check('openseed/data/catalogue.json', d, dict(d, items=[row, dict(other, source_id='unknown')]),
                   dict(d, items=[dict(row, file_count=0), other]), dict(d, items=[row, row]))

    def test_vehicle_source_overlap_is_not_a_duplicate_model_year(self):
        source = dict(id='X', rows=3, sha256=SHA, url='https://open.canada.ca/data/dataset/Z/resource/X/download/x')
        year = dict(year=2025, count=2)
        d = dict(dataset='https://open.canada.ca/data/en/dataset/Z', sources=[source], years=[year], count=2)
        self.check('carbench/data/index.json', d, dict(d, sources=[dict(source, id='Y')]), dict(d, count=3),
                   dict(d, years=[year, year], count=4, sources=[dict(source, rows=5)]))

    def test_din_union_is_bounded_and_ontario_retains_its_date(self):
        d = dict(checked_at=NOW, record_count=8, dpd_product_count=14, on_results_sha256=[SHA] * 36)
        for p in ['bc', 'on', 'ns', 'sk', 'nb']:
            d[p + '_dins'], d[p + '_checked_at'] = 2, PREV if p == 'on' else NOW
            d[p + '_edition'], d[p + '_sha256'] = '2026-12', SHA
        self.check('dincompare/data/coverage/status.json', d, dict(d, record_count=11),
                   dict(d, on_results_sha256=[SHA] * 35), dict(d, nb_dins=9), dict(d, bc_checked_at=PREV))

    def test_project_id_and_release_dates(self):
        row = dict(id='project', website='https://example.org', name='Project', release='v1', release_date='2026-11-15',
                   updated=None, categories=['A'], licences=[], platforms=[])
        d = dict(source_commit='0' * 40, checked_at=NOW, source_committed_at=PREV, projects=[row])
        self.check('selfhostfinder/data/catalogue.json', d, dict(d, projects=[row, row]),
                   dict(d, projects=[dict(row, release_date='2028-11-15')]))

    def test_reversed_museum_dates_and_swapped_record_links(self):
        row = dict(id='co1', start=1923, end=None, sourceYears={'from': 1923, 'to': 1907},
                   groups=['radio'], source='https://collection.sciencemuseumgroup.org.uk/objects/co1')
        d = dict(records=[row], count=1, scanned=4, sourceEdition='2026-05-07', sourceSha256=SHA, checkedAt=NOW)
        self.check('signalrelics/data/objects.json', d, dict(d, records=[dict(row, end=1907, sourceYears=None)]),
                   dict(d, records=[dict(row, id='co2')]), dict(d, records=[dict(row, start=1907)]))

    def test_tax_rate_components_do_not_stack_hst_and_gst(self):
        period = dict(rates={'GST': 5, 'QST': 9.975}, **{'from': '2019-01-01'})
        def doc(*periods):
            return dict(record_count=len(REGIONS), regions={k: dict(name=k, periods=list(periods)) for k in REGIONS})
        self.check('salestax/data/rates.json', doc(period), doc(period, period),
                   doc(dict(period, rates={'GST': 5, 'HST': 13})))

    def test_partial_and_complete_regulator_checks(self):
        d = dict(last_attempt=NOW, checked_at=PREV, source_checks={'a': PREV, 'b': NOW}, regulators=2,
                 failed_sources=['a'], failed_notice_indexes=[], failed_warning_lists=[])
        self.check('gamblingregulatorwatch/data/status.json', d, dict(d, failed_sources=['b']),
                   dict(d, source_checks={'a': NOW, 'b': NOW}, failed_sources=[]))

    def test_only_matching_direct_checks_can_advance_one_source(self):
        direct = dict(kind='direct', checked_at=NOW)
        d = dict(last_attempt=PREV, checked_at=PREV, source_checks={'a':PREV,'b':NOW}, regulators=2,
                 independent_checks={'b':direct},failed_sources=['a'],failed_notice_indexes=[],failed_warning_lists=[])
        self.check('gamblingregulatorwatch/data/status.json', d, dict(d, independent_checks={}),
                   dict(d, independent_checks={'b':dict(direct, kind='partial')}),
                   dict(d, independent_checks={'b':dict(direct, checked_at=PREV)}),
                   dict(d, source_checks={'a':NOW,'b':NOW}))

    def test_direct_recovery_preserves_hosted_regulator_failures(self):
        direct = dict(kind='direct', checked_at=NOW)
        d = dict(last_attempt=PREV, checked_at='2026-12-01T00:00:00Z', regulators=3,
                 source_checks={'mgcb': NOW, 'ksa': NOW, 'acma': PREV},
                 independent_checks={'mgcb': direct, 'ksa': direct},
                 failed_sources=['mgcb', 'ksa', 'acma'], failed_notice_indexes=[], failed_warning_lists=[])
        self.check('gamblingregulatorwatch/data/status.json', d,
                   dict(d, independent_checks={'mgcb': direct}),
                   dict(d, independent_checks={'mgcb': direct, 'ksa': dict(direct, kind='partial')}),
                   dict(d, independent_checks={'mgcb': direct, 'ksa': dict(direct, checked_at=PREV)}),
                   dict(d, checked_at=NOW), dict(d, failed_sources=[]))

    def test_cga_counts_and_failed_certificate_receipts_are_consistent(self):
        item = dict(licence_id='OGL/2023/174/0082', attempted=NOW[:10],
                    last_verified=PREV[:10], state='unavailable')
        roster = dict(edition=NOW[:10], rows=671, distinct=670)
        d = dict(last_attempt=NOW, checked_at=PREV, source_checks={'cga':NOW}, regulators=1,
                 failed_sources=[], failed_notice_indexes=[], failed_warning_lists=[], licences=684,
                 cga_register=roster, certificate_checks=[item], failed_certificate_checks=[item['licence_id']])
        self.check('gamblingregulatorwatch/data/status.json', d, dict(d, failed_certificate_checks=[]),
                   dict(d, cga_register=dict(roster,distinct=672)),dict(d, licences=669),
                   dict(d, cga_register=dict(roster,edition='2027-01-01')),
                   dict(d, certificate_checks=[dict(item,state='verified')],failed_certificate_checks=[]))

    def test_oldest_offshore_component_and_sitemap(self):
        d = dict(checked_at='2026-12-01', archive_checked_at='2026-12-03', investment_checked_at='2026-12-02',
                 oecd_checked_at='2026-12-03', trails_checked_at='2026-12-01', source_edition='2026-12-01',
                 country_count=5, jurisdiction_count=3, investigation_count=2, trail_count=1, sitemap_count=14,
                 entity_count=100, investment_latest_year=2025)
        self.check('offshorerecords/data/status.json', d, dict(d, checked_at=d['archive_checked_at']),
                   dict(d, trail_count=2))

    def test_weekly_profile_counts(self):
        d = dict(earliest='2026-12-01', latest='2026-12-08', editions=2, checked_at='2026-12-09',
                 country_software_rows=2, represented_servers=5, country_profiles=1, software_profiles=2, sitemap_pages=7)
        self.check('fedifootprint/data/status.json', d, dict(d, represented_servers=1), dict(d, sitemap_pages=6))

    def test_failed_label_check_keeps_earlier_date(self):
        d = dict(checked_at='2026-12-01', last_attempt='2026-12-02', reviewed_at='2026-11-01',
                 scheduled_sources=1, needs_review=['A'])
        self.check('maplelabel/data/status.json', d, dict(d, needs_review=[]), dict(d, needs_review=['A', 'B']))

    def test_page_histories_can_grow(self):
        d = dict(page_count=2, edition_count=2, receipt_count=3, sitemap_count=7)
        self.check('slowweb/data/status.json', d, dict(d, sitemap_count=6), dict(d, edition_count=1))

    def test_business_counts_cannot_predate_reference_month(self):
        d = dict(edition='June 2026', source_release='2026-08-02', checked_at=NOW,
                 table='https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601',
                 industry_groups=21, result_pages=25, geographies=60)
        self.check('mainstreetcensus/data/status.json', d, dict(d, source_release='2026-05-01'),
                   dict(d, table=d['table'].replace('3310', '1110')))

    def test_national_rate_tables_and_casualties(self):
        path = 'collisionledger/data/edition.json'
        d = dict(start='2024', end='2024', count=14, retrieved='2025-01-01')
        self.check(path, d, dict(d, count=13), dict(d, count=28))
        regions = ('Canada|Newfoundland and Labrador|Prince Edward Island|Nova Scotia|New Brunswick|Quebec|Ontario|'
                   'Manitoba|Saskatchewan|Alberta|British Columbia|Yukon|Northwest Territories|Nunavut').split('|')
        row = dict(year='2024', url='https://example.org/data-2024', counts=[3, 4, 3, 2, 5],
                   rates={key: [1, None, 2, 4, 5, 6] for key in regions})
        self.check(path, [row], [dict(row, counts=[4, 4, 3, 2, 5])],
                   [dict(row, rates=dict(row['rates'], Yukon=[1, 2]))], status=d)

    def test_rail_years_and_duplicate_ids(self):
        row = dict(date='2026-07-01', id='R26E0078', mode='Rail')
        d = dict(captured=NOW, firstYear=2024, sourceRows=3, records=[row])
        self.check('occurrenceatlas/data/rail.json', d, dict(d, records=[row, row]),
                   dict(d, records=[dict(row, id='R25E0078')]), dict(d, firstYear=2025))

    def test_local_races_and_equal_count_municipal_file_swap(self):
        path = 'municipalballot/data/status.json'
        d = dict(national_records=6, national_races=3, national_last_year=2022, local_last_year=2026,
                 count=4, checked_at=NOW, file_id=12345, sha256=SHA)
        self.check(path, d, dict(d, count=3), dict(d, national_records=2))
        rows = [dict(code='BC:' + name, name=name + ', BC', count=2,
                     file=hashlib.sha256(('BC:' + name).encode()).hexdigest()[:16] + '.json') for name in ['A', 'B']]
        index = dict(count=4, record_count=7, groups=rows, local_years=[2026], retrieved=NOW[:10])
        swapped = [dict(row, file=other['file']) for row, other in zip(rows, reversed(rows))]
        self.check(path, index, dict(index, groups=swapped), dict(index, local_years=[2022]), status=d)

    def test_toronto_schedule_can_skip_dates(self):
        days = ['2026-01-01', '2026-01-03']
        d = dict(dates=days, first=days[0], last=days[1], source_modified='2026-01-01', checked_at=NOW,
                 count=5, locations=3)
        self.check('recreationatlas/places/toronto-drop-in/status.json', d,
                   dict(d, dates=days + [days[-1]]), dict(d, locations=6))

    def test_mapped_rows_also_include_areas(self):
        d = dict(facilities=5, areas=3, withAgency=8, withMap=6, withState=6, withActivity=4,
                 exportDate='2026-12-01', checked=NOW)
        self.check('recreationatlas/us-data/status.json', d, dict(d, withMap=9), dict(d, areas=2))

    def test_recreation_prices_validate_each_source_and_allow_unchanged_editions(self):
        tables = {}
        for key, host, file, season in [
                ('ice', 'ice', 'youth-ice-rates-2026', '2026'),
                ('ski', 'ski', 'canada-lift-ticket-prices-2026-27', '2026-27'),
                ('clay', 'clay', 'canada-pottery-memberships-2026', '2026'),
                ('history', 'ice', 'canada-ice-price-history', 'multi-year'),
                ('rentals', 'ski', 'canada-ski-rental-prices-2026-27', '2026-27'),
                ('snowshoes', 'ski', 'canada-snowshoe-lenders-2026', '2026')]:
            stem = f'{key}/2026-12-14-{SHA[:12]}'
            item = dict(date='2026-12-14', capturedAt=PREV, file=stem+'.json', csv=stem+'.csv',
                        first='2026-12-12', latest='2026-12-13', season=season, rows=2, digest=SHA,
                        sha256='a'*64, source=f'https://{host}.meadowtrove.com/data/{file}.csv')
            tables[key] = dict(item, history=[item], checkedAt=NOW)
        d = dict(tables=tables, checkedAt=NOW, history=['2026-12-14'], rows=12, latest='2026-12-13')
        old = tables['ski']['history'][0]
        def changed(key, **fields):
            row = dict(tables[key]['history'][0], **fields)
            return dict(d, tables={**tables, key: dict(row, history=[row], checkedAt=NOW)})

        self.check('recreationatlas/data/prices/status.json', d, dict(d, rows=8), dict(d, history=[]),
                   dict(d, tables={k: t for k, t in tables.items() if k != 'snowshoes'}, rows=10),
                   changed('history', season='2027'), changed('rentals', source=old['source']),
                   changed('snowshoes', source=tables['snowshoes']['source'].replace('ski.', 'ice.')),
                   dict(d, tables=dict(tables, ice=tables['ski'])),
                   dict(d, tables=dict(tables, ski=dict(tables['ski'], checkedAt=PREV))),
                   dict(d, tables=dict(tables, ski=dict(tables['ski'], history=[dict(old, rows=1)]))),
                   dict(d, tables=dict(tables, ski=dict(tables['ski'], history=[old, old]))))

    def test_vendor_fees_match_the_public_rows_and_edition(self):
        path = 'marketweekend/data/booths/status.json'
        kinds = ['farmers market, one day', 'craft show, whole show', 'convention artist table, whole show']
        rows = [dict(type=kind, province='NS', key=str(i), checked='2026-12-14', fee_compared_cad=10)
                for i, kind in enumerate(kinds)]
        payload = json.dumps(rows, sort_keys=True, separators=(',', ':')) + '\n'
        d = dict(checkedAt=NOW, capturedAt=PREV, id=SHA, counts=dict.fromkeys(kinds, 1), provinces=1,
                 source='https://markets.meadowtrove.com/data/canada-booth-fees-2026-27.csv',
                 earliest='2026-12-14', latest='2026-12-14', history=1, rows=3,
                 fingerprint=hashlib.sha256(payload.encode()).hexdigest())
        self.check(path, d, dict(d, rows=2), dict(d, history=0), dict(d, latest='2026-12-20'),
                   dict(d, counts={kinds[0]: 1, kinds[1]: 2}), dict(d, source=d['source']+'.html'))
        current = dict(id=SHA, rows=rows)
        self.check(path, current, dict(current, id='a'*64), dict(current, rows=rows[:-1]),
                   dict(current, rows=[dict(rows[0], fee_compared_cad=90), *rows[1:]]), status=d)

    def test_grouped_totals_and_swapped_shards(self):
        for tool in ['consultationwatch', 'terminalpulse', 'pollutantledger']:
            keys = sorted(REGIONS) if tool == 'pollutantledger' else ['A', 'B']
            rows = [dict(label=k, count=3, file=f'group-{i}.json') for i, k in enumerate(keys, 1)]
            d = dict(groups=rows, count=3 * len(rows))
            swapped = [dict(r, file=other['file']) for r, other in zip(rows, reversed(rows))]
            self.check(tool + '/data/index.json', d, dict(d, count=d['count'] + 1), dict(d, groups=swapped))

    def test_draws_must_link_the_correct_round_in_both_url_formats(self):
        path = 'drawledger/data/edition.json'
        a = dict(number='91b', source='https://example.org/invitations.html?q=91b', date='2019-05-02',
                 score=530, invitations=175)
        b = dict(a, number='76', source='https://example.org/invitations-76.html', date='2019-04-03')
        d = dict(start=b['date'], end=a['date'], count=2, retrieved='2026-12-01')
        self.check(path, [a, b], [dict(a, source=b['source']), b], [a, dict(b, score=1201)], status=d)
