"""Keep record identity and coverage meaningful at unchanged headline counts."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import snapshot_imports as rules

NOW = '2026-12-05T10:00:00Z'
DAY = '2026-12-05'


class Relationships(unittest.TestCase):
    def rejects(self, fn, *args):
        try:
            value = fn(*args)
        except (KeyError, ValueError, TypeError):
            return
        self.assertFalse(value)

    def test_buoys_match_the_right_station_and_forecast_area(self):
        summary = dict(retrieved_at=NOW, stations=1, observations=1, forecasts=1)
        doc = dict(capturedAt=NOW, stations=[dict(id='a',forecastId='area')],
                   captures=[dict(capturedAt=NOW)], observations=[dict(id='x',capturedAt=NOW,stationId='a')],
                   forecasts=[dict(id='f',capturedAt=NOW,areaId='area')])
        self.assertTrue(rules.forecasts(summary, doc))
        for kind, field in [('observations','stationId'), ('forecasts','areaId')]:
            bad = deepcopy(doc)
            bad[kind][0][field] = 'unrelated'
            self.rejects(rules.forecasts, summary, bad)

    def test_airport_count_cannot_hide_a_missing_location(self):
        summary = dict(retrievedAt=NOW,airportCount=2,observationCount=3,forecastCount=2)
        doc = dict(retrievedAt=NOW,airports=[dict(icao='CYHZ'),dict(icao='CYVR')],
                   latestReports={'CYHZ':{}},captures=[dict(at=NOW,airports=['CYHZ','CYVR'],observations=3,forecasts=2)])
        self.assertTrue(rules.airports(summary, doc))
        self.rejects(rules.airports, summary, dict(doc, latestReports={'CXYZ':{}}))
        self.rejects(rules.airports, dict(summary,forecastCount=3), doc)
        doc['captures'].insert(0, dict(at='2026-12-04T00:00:00Z',observations=4,forecasts=1))
        self.rejects(rules.airports,summary,doc)

    def test_weekly_word_positions_stay_in_bounds(self):
        end = '2026-12-06'
        summary = dict(collection=1,weeks=1,headlines=2,stories_checked=end+'T12:23:45Z',through=end)
        doc = dict(collection=1,weeks=[dict(start='2026-11-30',size=2,words={'one':[0,1]})])
        self.assertTrue(rules.headlines(summary,doc))
        for ids in ([0,2],[1,1],[-1],[False]):
            doc['weeks'][0]['words']['one'] = ids
            self.rejects(rules.headlines,summary,doc)

    def test_status_can_omit_source_description_but_must_match_identity(self):
        src = dict(name='one',status='checked',url='https://example.org/')
        doc = dict(captured_at=NOW,checked_at=NOW,status='ready',schema=1,sources=[dict(src,detail='extra')])
        summary = dict(doc,id='maplephish',records=1,sources=[src])
        doc['records'] = [dict(id='a',count=2,queried_rows=4,months=[dict(label='2026-11',count=2)])]
        self.assertTrue(rules.summary_records('maplephish',summary,doc))
        doc['records'][0]['count'] = 1
        self.rejects(rules.summary_records,'maplephish',summary,doc)
        summary['id'] = 'scanreceipt'
        doc['records'] = [dict(id='a',scanned_at=NOW,request_count=1,requests=[{}])]
        self.assertTrue(rules.summary_records('scanreceipt',summary,doc))
        self.rejects(rules.summary_records,'scanreceipt',summary,dict(doc,sources=[dict(src,name='other')]))
        doc['records'][0]['requests'] = []
        self.rejects(rules.summary_records,'scanreceipt',summary,doc)

    def test_registry_and_ris_difference_requires_exact_counts_ids_and_bound_rows(self):
        rows = [[1,'One',True,{}, {},0,'0'], [2,'Two',False,{'24':1},{'64':1},256,str(2**64)]]
        info = dict(count=2,routed=1,min_peers=10,registry='2026-12-20',v4='2026-12-22',
                    v6='2026-12-22',retrieved='2026-12-22')
        self.rejects(rules.network_summary,info,rows)
        proof = dict(ipv4=1,ipv6=1,either=1,both_sources=0,registry_only=[1],ris_only=[2],
                     rows_sha256=rules.encoded_hash(rows))
        info['visibility'] = proof
        self.assertTrue(rules.network_summary(info,rows))
        for change in (dict(either=2),dict(ipv4=True),dict(both_sources=1),dict(registry_only=[]),
                       dict(ris_only=[1]),dict(rows_sha256='0'*64)):
            self.rejects(rules.network_summary,dict(info,visibility=dict(proof,**change)),rows)
        self.rejects(rules.network_summary,dict(info,v4='2026-12-23'),rows)
        self.rejects(rules.network_summary,dict(info,min_peers=1),rows)
        rows[1][1]='Other'
        self.rejects(rules.network_summary,info,rows)

    def test_registry_counts_allow_routed_without_observed_prefix(self):
        row = [1,'Example',True,{}, {},0,'0']
        info = dict(count=1,routed=1)
        self.assertTrue(rules.network_summary(info,[row]))
        self.rejects(rules.network_summary,dict(info,count=2,routed=2),[row,row])
        row[3] = {'33':1}
        self.rejects(rules.network_summary,info,[row])
        doc = dict(month='2026-10',routes=DAY,csv='https://example.org/dbip-city-lite-2026-10.csv.gz',
                   nro_sha256='a'*64,sha1='a'*40,shards=2)
        self.assertTrue(rules.footprint(doc))
        self.rejects(rules.footprint,dict(doc,month='2026-09'))
        reports = dict(fields=['ip','targets','reports','destination_port','protocol'],checked=4,
                       rows=[['192.0.2.1',12,18,80,6]])
        self.assertTrue(rules.visitor_reports(reports))
        self.rejects(rules.visitor_reports,dict(reports,rows=reports['rows']*2))

    def test_sales_extension_channels_reconcile_after_canonicalization(self):
        info = dict(extensions=1)
        periods = dict(all=[78,500,1000],all_retail=[47,650,1000],all_wholesale=[31,280,360])
        self.assertTrue(rules.extensions(info,{'.bot':periods}))
        self.rejects(rules.extensions,info,{'.bot ':periods})
        self.rejects(rules.extensions,info,{'.bot':dict(periods,all=[79,500,1000])})
        self.rejects(rules.extensions,info,{'.bot':dict(periods,all=[78,500,900])})

    def test_survey_dates_and_region_recount(self):
        info = dict(institutions=2,regions=2,retrieved=DAY,observed_from=DAY,observed_through=DAY)
        doc = dict(source=dict(retrieved=NOW,sha256='f'*64),
                   records=[dict(id='a',observed=DAY,region='BC'),dict(id='b',observed=DAY,region='NS')])
        self.assertTrue(rules.museums(info,doc))
        doc['records'][0]['region'] = 'NS'
        self.rejects(rules.museums,info,doc)

    def test_non_current_captures_and_media_identity(self):
        groups = [dict(slug='moon',records=[dict(id='a')])]
        row = dict(id='a',title='Moon',type='image',date=NOW,checkedAt=NOW)
        self.assertTrue(rules.media([row],groups))
        self.rejects(rules.media,[dict(row,id='b')],groups)
        capture = dict(file='./data/captures/20261205T100000001200Z.json',capturedAt=NOW,count=5)
        self.assertTrue(rules.marine(dict(captures=[capture])))
        self.rejects(rules.marine,dict(captures=[dict(capture,capturedAt='2026-12-04T10:00:00Z')]))

    def test_sites_with_no_map_or_year_are_accounted_for(self):
        info = dict(source_sha256='a'*64,sites_sha256='b'*64,checked_at=NOW,latest_fiscal_year='2025-2026')
        doc = dict(info,by_region=[dict(region='Ontario',sites=2,mapped=1)],
                   by_fiscal_year=[dict(year='',sites=1),dict(year='2025-2026',sites=1)])
        info.update(count=2,mapped=1)
        self.assertTrue(rules.sites(info,doc))
        for fields in [dict(sites_sha256='c'*64),dict(mapped=2),dict(source_sha256='b'*64)]:
            self.rejects(rules.sites,dict(info,**fields),doc)
        doc['by_fiscal_year'][0]['sites']=0
        self.rejects(rules.sites,info,doc)

    def test_public_formats_are_verified_by_the_parser_fixtures(self):
        info = dict(reviewed=DAY,formats={'LTE':'0.6.0','NR':'0.5.0','Phone state':'0.4.0'})
        doc = dict(reviewed=DAY,formats=[dict(name=k,version=v,rows=4,recognized=3,rejected=1)
                                      for k,v in info['formats'].items()])
        self.assertTrue(rules.formats(info,doc))
        for change in [dict(name='NR'),dict(version='0.7.0'),dict(recognized=2),dict(rejected=0,recognized=4)]:
            bad=deepcopy(doc)
            bad['formats'][0].update(change)
            self.rejects(rules.formats,info,bad)

    def test_reference_collections_keep_all_destinations(self):
        from import_checks import REGIONS
        rows = [dict(code=k,care='Clinic',register='Registry',url='example.org',directory='example.org/dir') for k in REGIONS]
        self.assertTrue(rules.doctor_regions(dict(regions=rows)))
        self.rejects(rules.doctor_regions,dict(regions=rows[1:]))
        item = dict(id='a',date=DAY,url='https://example.org/',title='Notice',publisher='Source',topics=['Safety'])
        self.assertTrue(rules.advisories(dict(reviewed=DAY,records=[item])))
        self.rejects(rules.advisories, dict(reviewed=DAY,records=[item,item]))
