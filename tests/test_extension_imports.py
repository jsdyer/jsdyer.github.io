"""Exercise cross-file joins, retention and same-count corruption."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import extension_imports as checks


class PublishedEditions(unittest.TestCase):
    def rejects(self, check, status, data):
        try:
            result = check(status, data)
        except ValueError:
            return
        self.assertFalse(result)

    def test_atlas_country_counts_are_a_subset(self):
        status = dict(last_success='2026-02-01T12:20:55Z', targets=1, traces=5)
        row = dict(id='2026-02-01T1220Z', at=status['last_success'], file='runs/2026-02-01T1220Z.json',
                   targets=1, traces=5, eligible=4, left_country=3)
        self.assertTrue(checks.atlas(status, dict(captures=[row])))
        for bad in (dict(row, left_country=5), dict(row, file='runs/other.json'), dict(row, targets=2)):
            self.rejects(checks.atlas, status, dict(captures=[bad]))

    def test_feed_keeps_older_titles_without_refreshing_their_dates(self):
        stamp = '2026-03-04T05:00:00Z'
        current = dict(status='ok', checked_at=stamp, last_success_at=stamp,
                       items=[dict(url='https://example.org/new', published='')])
        retained = dict(status='unavailable', checked_at=stamp, last_success_at='2026-03-01T05:00:00Z',
                        items=[dict(url='https://example.net/post', published='2026-02-28T06:00:00Z')])
        empty = dict(retained, items=[], last_success_at=None)
        data = dict(checked_at=stamp, captures=dict(good=current, old=retained, new=empty))
        s = dict(checked_at=stamp[:10], sites=2, headlines=2, unavailable=2, latest_publisher_date='2026-02-28')
        self.assertTrue(checks.feeds(s, data))
        self.rejects(checks.feeds, dict(s, unavailable=1), data)
        self.rejects(checks.feeds, dict(s, latest_publisher_date=stamp[:10]), data)
        retained['last_success_at'] = None
        self.rejects(checks.feeds, s, data)

    def test_package_digest_and_repository_membership_are_independent(self):
        stamp = '2025-01-01'
        package = dict(repo='a', version='1')
        data = dict(checked_at=stamp, repositories=[dict(id='a')], projects={'é': dict(project='é', packages=[package])},
                    config=dict(default_projects=['é'], default_repositories=['a']))

        def fingerprint():
            return sha256((json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()).hexdigest()

        s = dict(checked_at=stamp, count=1, repository_count=1, sha256=fingerprint())
        self.assertTrue(checks.packages(s, data))
        package['version'] = '2'
        self.rejects(checks.packages, s, data)
        package['repo'] = 'unknown'
        self.rejects(checks.packages, dict(s, sha256=fingerprint()), data)

    def test_extension_rounding_and_merged_spellings(self):
        s = dict(checked_at='2026-01-01', extensions=1)
        sales = dict(sale_count=3, price_sum=100, price_avg=33.33, price_max=55)
        data = dict(checked_at=s['checked_at'], source_sha256='a'*64, source_rows=2,
                    records=[dict(extension='.bot', slug='tld-bot', periods={'1y': sales})],
                    definitions={'1y': 'Year'})
        self.assertTrue(checks.market(s, data))
        for bad in (dict(sales, sale_count=0), dict(sales, price_avg=33.34), dict(sales, price_max=30)):
            data['records'][0]['periods']['1y'] = bad
            self.rejects(checks.market, s, data)

    def test_trademark_preserves_missing_filing_dates_and_padded_ids(self):
        s = dict(checked_at='2026-01-01', record_count=1)
        row = dict(number='0057672', name='Example', filed=None, advertised=None, registered='1907-01-18')
        data = dict(checked_at=s['checked_at'], records=[row])
        self.assertTrue(checks.trademarks(s, data))
        row['filed'] = '1908-01-18'
        self.rejects(checks.trademarks, s, data)
        row['number'] = 'invalid'
        self.rejects(checks.trademarks, s, data)

    def test_field_pairs_require_exact_domestic_matches_but_totals_are_independent(self):
        s = dict(checked_at='2026-03-01', revenue_checked_at='2026-02-28', tuition_fields=2, tuition_values=2,
                 tuition_places=1, international_pairs=2, graduate_fields=1, revenue_areas=1)
        total = 'Total, field of study'
        year = '2009/2010'
        pair = [[5000, 'p'], 12000]
        data = dict(checked_at=s['checked_at'], revenue_checked_at=s['revenue_checked_at'],
                    revenue={'Canada': {}}, earnings={'Law': {}},
                    tuition={total: {'Canada': {year: 4942}}, 'Law': {'Canada': {year: [5000, 'p']}}},
                    comparison={'Undergraduate': {total: {'Canada': {year: [4939, 15942]}},
                                                  'Law': {'Canada': {year: pair}}},
                                'Graduate': {total: {'Canada': {year: ['..', 11000]}}}})
        self.assertTrue(checks.tuition(s, data))
        pair.reverse()
        self.rejects(checks.tuition, s, data)
        pair.reverse()
        pair[1] = '..'
        self.rejects(checks.tuition, s, data)

    def test_rebate_changes_must_belong_to_the_correct_edition(self):
        s = dict(edition='2026-02-09', count=1)
        p = dict(id='on-a', jurisdictions=['ON'], url='https://rebatehub.ca/rebates/on-a')
        data = dict(programs=[p], updatedAt=s['edition'], count=1, changes={'on-a': {'New listing': []}},
                    comparedWith='2026-02-08', removed=[])
        self.assertTrue(checks.rebates(s, data))
        self.rejects(checks.rebates, s, dict(data, comparedWith='2026-02-10'))
        self.rejects(checks.rebates, s, dict(data, changes={'old': {'New listing': []}}))
        p['id'] = 'on-b'
        self.rejects(checks.rebates, s, dict(data, changes={}))

    def test_place_names_can_repeat(self):
        row = dict(p='BC', n='Sample', lat=50, lon=-126, population=0)
        s = dict(place_count=2)
        self.assertTrue(checks.places(s, [row, dict(row, lat=51)]))
        self.rejects(checks.places, s, [row, dict(row)])
        self.rejects(checks.places, s, [row, dict(row, lon=126)])

    def test_leap_days_and_signed_offsets(self):
        s = dict(first='2024-02-28', last='2024-03-01', checked='2024-03-02')
        data = dict(s, offset=[11, 0, -9], error=[1, 2, 1])
        self.assertTrue(checks.rotation(s, data))
        self.rejects(checks.rotation, s, dict(data, offset=[11, -9], error=[1, 1]))
        self.rejects(checks.rotation, s, dict(data, error=[-1, 2, 1]))

    def test_streets_do_not_merge_shared_or_blank_municipal_ids(self):
        s = dict(count=3, boroughs=['East', 'West'], topics=[], types=['voie'])
        row = dict(id='88-'+'a'*16, sourceId='88', boroughs=['East'], type='voie', topics=[])
        rows = [row, dict(row, id='88-'+'b'*16), dict(row, sourceId='', id='place-'+'c'*16, boroughs=['West'])]
        self.assertTrue(checks.streets(s, rows))
        self.rejects(checks.streets, dict(s, boroughs=['West']), rows)
        rows[1]['id'] = '88'
        self.rejects(checks.streets, s, rows)

    def test_case_signatures_distinguish_companies_with_the_same_name(self):
        s = dict(record_count=2, first_entry_date='2020-02-01', latest_entry_date='2024-01-02')
        case = dict(name='Company', signature='a'*64, date=s['latest_entry_date'], links=['https://example.org'])
        rows = [case, dict(case, signature='b'*64, date=s['first_entry_date'])]
        self.assertTrue(checks.cases(s, rows))
        self.rejects(checks.cases, dict(s, first_entry_date='2020-01-01'), rows)
        rows[1]['signature'] = case['signature']
        self.rejects(checks.cases, s, rows)

    def test_branches_do_not_share_the_main_route_distance_order(self):
        s = dict(retrieved_at='2026-01-01', source_modified='2025-11-11', stations=3, bridges=1)
        stop = dict(id='1', number='1', branch=False, km=3)
        data = dict(retrieved_at=s['retrieved_at'], source_modified=s['source_modified'], default_stop='1',
                    featured=['3-4'], bridges=[dict(branch=False, clearance=None, km=2)],
                    stops=[stop, dict(stop, id='2', number='2', branch=True, km=7),
                           dict(stop, id='3-4', number='3/4', km=5)])
        self.assertTrue(checks.locks(s, data))
        self.rejects(checks.locks, s, dict(data, default_stop='4'))
        data['stops'][1]['branch'] = False
        self.rejects(checks.locks, s, data)
