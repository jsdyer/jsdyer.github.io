"""Economic monitor fixtures are synthetic. No collector or network access is required."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from economic_imports import CHECKS
import import_checks


class EconomicChecks(unittest.TestCase):
    def test_international_rates_have_independent_dates_and_a_carried_policy_setting(self):
        from datetime import date, timedelta
        now='2026-12-23T07:00:00Z'
        history=[[(date(2025,12,23)+timedelta(days=2*i)).isoformat(),4.25] for i in range(183)]
        daily=dict(status='ok',checkedAt=now,lastSuccessAt=now,observations=history)
        policy=dict(daily,observations=[['2025-02-03',35.5],['2026-05-03',35]])
        doc=dict(chile=daily,turkiye=daily,repo=policy)
        self.check('bankrates/international.json', doc,
                   dict(doc,chile=dict(daily,observations=history[::-1])),
                   dict(doc,repo=dict(policy,observations=policy['observations'][1:])),
                   dict(doc,turkiye=dict(daily,observations=history[:80]+history[95:])),
                   dict(doc,chile=dict(daily,observations=history+[['2026-12-23',True]])),
                   dict(doc,turkiye=dict(daily,lastSuccessAt=None)),
                   dict(doc,repo=dict(policy,observations=[['2025-02-03',34],['2026-12-24',35]])))

    def check(self, path, good, *bad):
        label, rule = CHECKS[path]
        self.assertTrue(rule(good))
        slug = path.split('/')[0]
        url = 'https://coolcode.ca/' + path
        with patch.dict(import_checks.CHECKS, CHECKS):
            self.assertEqual(import_checks.check_import(slug, url, good), [])
            for i, broken in enumerate(bad):
                with self.subTest(path=path, change=i):
                    self.assertEqual(import_checks.check_import(slug, url, broken), ['Check ' + label])

    def test_weekly_and_daily_money_series_share_an_axis(self):
        rate = dict(group='rates', data=[-0.01, None, None])
        fx = dict(group='fx', data=[1.31, 1.30, 1.29])
        doc = dict(built='2026-01-05T12:00:00Z', dates=['2026-01-01', '2026-01-02', '2026-01-05'],
                   source='https://www.bankofcanada.ca/valet/observations/V80691311,FXUSDCAD/json',
                   calendar=dict(events=[dict(date='2026-04-08')]),
                   tracks=dict(V80691311=rate, FXUSDCAD=fx))
        self.check('bankrates/snapshot.json', doc, dict(doc, dates=doc['dates'][::-1]),
                   dict(doc, tracks=dict(V80691311=fx, FXUSDCAD=rate)),
                   dict(doc, tracks=dict(V80691311=rate, FXEURCAD=fx)),
                   dict(doc, tracks=dict(V80691311=dict(rate, data=[-0.01, None]), FXUSDCAD=fx)),
                   dict(doc, tracks=dict(V80691311=rate, FXUSDCAD=dict(fx, data=[1.3, 0, 1.2]))))

    def test_forecasts_link_only_to_their_own_future_decision(self):
        host = 'https://www.bankofcanada.ca/2023/11/'
        day = '2023-11-15'
        a = dict(edition='2023 Q3', published='2023-11-06', target='2023-11', decision=day,
                 source=host + 'markets-participants-survey-third-quarter-of-2023/',
                 respondents=24, low=3.5, median=4.0, high=4.25, actual=4.5)
        b = dict(a, target='2024-01', actual=None, decision=None)
        doc = dict(retrieved='2023-11-16', receipts=[a, b], decisions={day: 4.5},
                   announcements={day: host + 'fad-press-release-' + day + '/'})
        self.check('scorecard/data/scorecard.json', doc, dict(doc, receipts=[a, a]),
                   dict(doc, receipts=[dict(a, published=day)]), dict(doc, decisions={day: 4.25}),
                   dict(doc, receipts=[dict(a, median=3.25), b]),
                   dict(doc, receipts=[dict(a, target='2023-12'), b]),
                   dict(doc, receipts=[dict(a, actual=None, decision=None), b]),
                   dict(doc, receipts=[a, dict(b, actual=4.5)]),
                   dict(doc, receipts=[a, dict(b, edition='2023 Q4')]),
                   dict(doc, announcements={day: host + 'fad-press-release-2023-11-16/'}))

    def test_metro_columns_keep_their_meaning_across_year_boundary(self):
        measures = ['Unemployment rate', 'Employment rate', 'Participation rate',
                    'Employment', 'Unemployment', 'Labour force', 'Population']
        metros = [dict(id=code, name='Place ' + code, province='Province', smallSample=False)
                  for code in ('001', '205', '932', '933')]
        doc = dict(start='2025-12', through='2026-02', count=4, measures=measures, metros=metros,
                   months=['2025-12', '2026-01', '2026-02'], retrieved='2026-03-05',
                   checked_at='2026-03-06T11:00:00Z')
        self.check('metroeconomy/data/summary.json', doc, dict(doc, months=doc['months'][::2]),
                   dict(doc, metros=[*metros[:3], metros[0]]), dict(doc, start='2025-01'),
                   dict(doc, measures=measures[1:] + measures[:1]), dict(doc, count=3))

    def test_provincial_signature_and_same_size_history_corruption(self):
        checked = '2026-11-25T12:00:00Z'

        def capture(rows, time):
            sig = sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
            return dict(source='ns', prices=rows, captured_at=time, signature=sig)

        a = dict(id='ns-zone1-regular-self', province='NS', zone='Zone 1', fuel='regular',
                 service='self', min=123.0, max=124.0, effective_date='2026-11-24')
        b = dict(a, min=None, max=122.9)
        history = [capture([a], '2026-11-24T07:10:00Z'), capture([b], checked)]
        # After a reversion the matching historical edition need not be last.
        def document(row, archive):
            return dict(row_count=1, last_attempt_at=checked, history=archive,
                        sources=[dict(id='ns', prices=[row], checked_at=checked)])

        switched = dict(a, zone='Zone 2')
        inverse = dict(a, min=125.0)
        self.check('fuelwindow/data/prices.json', document(a, history),
                   document(a, [history[-1]]), document(a, [dict(history[0], prices=[b])]),
                   document(switched, [capture([switched], checked)]),
                   document(inverse, [capture([inverse], checked)]),
                   document(a, [*history, history[0]]))

    def test_city_counts_only_include_the_latest_month(self):
        a = dict(id='v735093', city='Halifax, Nova Scotia', prices={'2026-04': 150.5})
        b = dict(id='v735088', city='Vancouver, British Columbia', prices={'2026-05': 160.9})
        doc = dict(cities=[a, b], months=['2026-04', '2026-05'], edition='2026-05',
                   city_count=1, unit='cents per litre')
        self.check('fuelwindow/data/city-prices.json', doc, dict(doc, city_count=2),
                   dict(doc, cities=[dict(a, id=b['id']), dict(b, id=a['id'])]),
                   dict(doc, cities=[dict(a, prices={'2026-03': 150.5}), b]),
                   dict(doc, cities=[a, dict(b, prices={'2026-05': True})]),
                   dict(doc, edition='2026-04'), dict(doc, unit='CAD per litre'))

    def test_job_bank_shards_warnings_and_positions(self):
        fields = ['low', 'median', 'high', 'annual', 'source', 'reference_period',
                  'revision_date', 'comment', 'benefits_percent']
        doc = dict(sha256='a' * 64, data_version='a' * 16, occupation_count=2, region_count=2,
                   occupations={'00001': {}, '30111': {}}, shards=['0', '3'], fields=fields,
                   regions={'ER00': dict(province='NAT'), 'ER1110': dict(province='PEI')},
                   row_count=4, published_median_count=3, annual_row_count=1,
                   quality_warnings=[dict(noc='30111', region='ER1110')])
        self.check('wagewindow/data/index.json', doc,
                   dict(doc, regions={'ER00': dict(province='PEI'), 'ER1110': dict(province='NAT')}),
                   dict(doc, shards=['1', '3']), dict(doc, data_version='a' * 15 + 'b'),
                   dict(doc, fields=['median', 'low', *fields[2:]]), dict(doc, row_count=5),
                   dict(doc, quality_warnings=[dict(noc='11111', region='ER1110')]))

    def test_late_cpi_start_is_not_an_internal_gap_or_a_vector_swap(self):
        a = dict(value=103.5, flag='')
        b = dict(value=None, flag='..')
        canada = {'2002-11': a, '2002-12': b, '2003-01': a}
        city = {'2002-12': a, '2003-01': a}
        key = 'Iqaluit, Nunavut'
        doc = dict(table='18100004', unit='2002=100', adjustment='Not seasonally adjusted',
                   vectors={'Canada': 'v41690973', key: 'v41713432'}, series={'Canada': canada, key: city})
        bad = deepcopy(doc)
        del bad['series']['Canada']['2002-12']
        self.check('wagewindow/data/cpi.json', doc, bad,
                   dict(doc, vectors={'Canada': 'v41713432', key: 'v41690973'}),
                   dict(doc, series={'Canada': canada, key: {'2002-12': a}}),
                   dict(doc, series={'Canada': canada, key: {'2003-01': dict(a, flag='F')}}))

    def test_income_thresholds_keep_suppression_distinct_from_zero(self):
        cells = [dict(value=i * 1000, quality='A', vector='v' + str(i + 1)) for i in range(9)]
        a = dict(geo='Canada', group='Economic families', concept='After-tax income', thresholds=cells)
        missing = dict(value=None, quality='', vector='')
        b = dict(a, geo='Example', thresholds=[dict(missing, quality='F', vector='v12')] + [missing] * 8)
        doc = dict(profiles=[a, b], table='11100192', unit='2024 constant dollars')
        self.check('budgetmirror/data/income-deciles.json', doc,
                   dict(doc, profiles=[a, dict(b, thresholds=[dict(cells[0], vector='v12', quality='F')] + [missing] * 8)]),
                   dict(doc, profiles=[a, dict(b, thresholds=[cells[0]] + [missing] * 8)]),
                   dict(doc, profiles=[dict(a, thresholds=cells[::-1]), b]),
                   dict(doc, profiles=[dict(a, thresholds=[missing] + cells[1:]), b]),
                   dict(doc, profiles=[a, dict(b, thresholds=[missing] * 8)]))

    def test_benefits_count_each_program_and_published_year_separately(self):
        source = 'https://www.canada.ca/en/services/benefits/calendar.html'
        old = dict(source=source + '#gst', region='CA', dates=['2026-01-05', '2026-04-02'])
        new = dict(source=source + '#cgeb', region='CA', dates=['2026-07-03', '2026-10-05'])
        doc = dict(source=source, programs={'gst': old, 'cgeb': new}, record_count=4)
        self.check('benefitcalendar/data/calendar.json', doc, dict(doc, record_count=5),
                   dict(doc, programs={'gst': new, 'cgeb': old}),
                   dict(doc, programs={'gst': old, 'cgeb': dict(new, dates=['2026-07-03', '2027-01-05'])}),
                   dict(doc, programs={'gst': old, 'cgeb': dict(new, dates=['2026-07-03'] * 2)}))

    def test_salary_adjustments_can_share_dates_but_not_codes_or_missing_steps(self):
        a = dict(code='A', date='2025-01-01', amounts=[20000, 22000])
        b = dict(code='B', date='2025-01-01', amounts=[21000, 23000])
        default = dict(level='X-01', step=2, **{'from': a['date'], 'to': b['date']})
        doc = dict(unit='annual salary', currency='CAD', levels={'X-01': [a, b]}, default=default, also=[])
        self.check('paygrid/data/rates.json', doc,
                   dict(doc, levels={'X-01': [a, dict(b, code='A')]}),
                   dict(doc, levels={'X-01': [a, dict(b, amounts=[21000])]}),
                   dict(doc, levels={'X-01': [a, dict(b, amounts=b['amounts'][::-1])]}),
                   dict(doc, default=dict(default, step=3)), dict(doc, default=dict(default, to='2024-12-31')),
                   dict(doc, also=[doc]))


if __name__ == '__main__':
    unittest.main()
