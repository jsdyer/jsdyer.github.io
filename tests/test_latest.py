"""Offline selection and retention checks for the V2 public data feed."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import collect_latest as collector
import latest_data as data

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)


def item(key='one', when='2026-12-04', **changes):
    return dict(data.story(key, when, 'Published', 'Example', 'A public record.',
                           '/sample/?q=test', 'https://example.org/record', 'Example', 3), **changes)


def run(rows, previous=None, now=NOW):
    return collector.collect(previous or {}, now, {'sample': lambda _: rows})


class CollectionTests(unittest.TestCase):
    def test_window_uses_utc_calendar_dates_and_rejects_future_observations(self):
        rows = [item('expiry','2026-11-04'), item('first','2026-11-05'),
                item('today'), item('future','2026-12-05'),
                item('past','2026-12-04T20:00:00+09:00'),
                item('later','2026-12-04T07:01:00-05:00')]
        result = run(rows,now=NOW.astimezone(timezone(timedelta(hours=13))))
        self.assertEqual([r['when'] for r in result['items']],
                         ['2026-12-04T11:00:00Z','2026-12-04','2026-11-05'])
        with self.assertRaises(ValueError):
            collector.stamp('2026-12-04T10:00:00')

    def test_updated_story_keeps_first_seen_and_stable_id(self):
        a = run([item()])
        b = run([item(title='Corrected')],a,NOW+timedelta(hours=1))
        self.assertEqual(b['items'][0]['title'],'Corrected')
        self.assertEqual(b['items'][0]['id'],a['items'][0]['id'])
        self.assertEqual(b['items'][0]['first'],a['checked'])
        self.assertEqual(run([],b)['items'],b['items'])
        self.assertFalse(run([],b,NOW+timedelta(days=30))['items'])

    def test_daily_limit_prefers_weight_and_breaks_ties_deterministically(self):
        rows = [item(str(i),weight=w) for i,w in enumerate([2,3,3,5])]
        result = run(rows)
        self.assertEqual([r['weight'] for r in result['items']],[5,3])
        self.assertEqual(result,run(list(reversed(rows))))

    def test_partial_failure_preserves_previous_source_and_discards_partial_rows(self):
        previous = run([item()])
        def broken(_):
            yield item('partial')
            raise ValueError('incomplete file')
        result = collector.collect(previous,NOW+timedelta(days=1),
                                   {'sample':broken,'empty':lambda _:[]})
        self.assertEqual(result['items'],previous['items'])
        self.assertEqual(result['sources']['sample'],dict(ok=previous['checked'],failed=True))
        with self.assertRaises(RuntimeError):
            collector.collect(previous,NOW,{'sample':broken})
        with self.assertRaises(RuntimeError):
            run([item(),item(title='Conflicting duplicate')])

    def test_destination_validation(self):
        for bad in ['/other/', '//outside.example/', '/sample/../other/', '/sample/%2e%2e/other/']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                collector.valid('sample',item(url=bad))
        for bad in ['http://example.org/', 'javascript:bad()', 'https://user@example.org/']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                collector.valid('sample',item(source=bad))


class SelectionTests(unittest.TestCase):
    def test_closest_division_and_exact_roll_link(self):
        row = dict(session='45-1',number=12,date='2026-12-03',subject='A motion',
                   bill='C-1',outcome='Agreed To',totals=[101,100,4])
        result, = data.votes(lambda _:dict(votes=[dict(row,number=11,totals=[200,1,0]),row]))
        self.assertIn('#q=45-1+%2312',result['url'])
        self.assertTrue(result['source'].endswith('/45/1/12'))
        self.assertIn('4 paired',result['detail'])

    def test_market_extremes_ignore_missing_values_and_tied_high(self):
        values = [1.3]*19+[None,1.4,1.35,1.4]
        dates = [(NOW+timedelta(days=i)).date().isoformat() for i in range(len(values))]
        snapshot = dict(dates=dates,tracks={'FXUSDCAD':dict(group='fx',data=values)},
                        source='https://www.bankofcanada.ca/valet/observations/series/json')
        with patch.dict(data.CONFIG,bank_series=['FXUSDCAD']):
            result, = data.markets(lambda _:snapshot)
        self.assertEqual(result['when'],dates[20])
        self.assertIn('20 readings',result['title'])
        self.assertIn('start_date='+dates[0],result['source'])

    def test_border_ignores_ranges_and_uses_report_time(self):
        row = dict(reported_at='2026-12-04T00:00:00Z',local_time='2026-12-03 17:00',
                   crossing='example',crossing_name='Example',lower=60,upper=60,status='numeric')
        result, = data.borders(lambda _:[row,dict(row,lower=90,upper=120)])
        self.assertEqual(result['when'],row['reported_at'])
        self.assertIn('60-minute',result['title'])
        self.assertEqual(result['url'],'/borderpulse/?crossing=example&day=2026-12-03#quick')

    def test_buoy_revisions_take_precedence_even_when_withdrawn_or_out_of_order(self):
        def reading(hour,value,revision=0):
            return dict(stationId='a',observedAt=(NOW+timedelta(hours=hour)).isoformat(),
                        capturedAt=(NOW+timedelta(hours=hour,minutes=revision)).isoformat(),
                        measurements={'waveM':value},source='https://example.org/reading')
        rows = [reading(i,1) for i in range(-12,0)]+[reading(0,2)]
        ledger = dict(stations=[dict(id='a',name='Bank')],observations=rows)
        self.assertEqual(len(list(data.waves(lambda _:ledger))),1)
        rows.insert(0,reading(0,None,5))
        self.assertEqual(list(data.waves(lambda _:ledger)),[])

    def test_airport_pair_requires_same_instant_and_regular_observation(self):
        t = int(NOW.timestamp())
        def obs(code,temp,stamp=t,kind='METAR'):
            return dict(icaoId=code,temp=temp,obsTime=stamp,metarType=kind)
        files={'CYVR':[obs('CYVR',10),obs('CYVR',30,t+1)],
               'CYHZ':[obs('CYHZ',-5),obs('CYHZ',-40,t+1,'SPECI'),obs('CYHZ',-40,t+2)]}
        result, = data.airports(lambda path:dict(observations=files[Path(path).stem]))
        self.assertIn('15°C',result['title'])
        self.assertIn('20261204_1200',result['source'])

    def test_ambiguous_bird_times_remain_date_only_and_explicit_offsets_survive(self):
        site=dict(key='on',label='Park',city='Toronto')
        record=dict(count=500,valid=True,checklist='https://ebird.org/checklist/example')
        for stamp,want in [('2026-11-01 01:30','2026-11-01'),
                           ('2026-11-01T01:30:00-05:00','2026-11-01T01:30:00-05:00'),
                           ('2026-11-03','2026-11-03')]:
            result, = data.birds(lambda _:dict(sites=[site],records=[dict(name='Goose',on=dict(record,date=stamp))]))
            self.assertEqual(result['when'],want)

    def test_space_uses_same_utc_day_and_closest_distance(self):
        row=dict(name='Example',km=100000,lunar=.26,approach='2026-12-03T23:30:00-01:00',url='https://example.org')
        files={'nasa/data/index.json':dict(captures=[dict(date='2026-12-04',status={'asteroids':'ok'})]),
               'nasa/data/captures/2026-12-04.json':dict(asteroids=[row,dict(row,km=200000),
                       dict(row,km=100,approach='2026-12-05T01:00:00Z')])}
        result, = data.space(files.__getitem__)
        self.assertIn('100,000 km',result['title'])

    def test_recalls_link_to_results_and_exclude_archived_or_unlinked_rows(self):
        row=dict(title='Product',id='1',org='CFIA',updated='2026-12-02',
                 url='https://recalls-rappels.canada.ca/en/example')
        result, = data.recalls(lambda _:dict(rows=[row,dict(row,archived=True),dict(row,url=None)]))
        self.assertEqual(result['url'],'/recallradar/?issuer=CFIA#results-title')
        self.assertEqual(result['source'],row['url'])

    def test_consultation_uses_opening_date(self):
        files={'consultationwatch/data/index.json':dict(groups=[dict(label='Accepting input',file='open.json')]),
               'consultationwatch/data/open.json':[['Consultation','','Department','2026-11-30',
                                                     '2027-01-01','','','https://example.org','','C-123']]}
        result, = data.consultations(files.__getitem__)
        self.assertEqual(result['when'],'2026-11-30')
        self.assertIn('q=C-123',result['url'])


if __name__=='__main__':
    unittest.main()
