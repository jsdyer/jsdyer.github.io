"""Published transport histories can have matching totals and still join the wrong records."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import import_checks
from transport_imports import CHECKS, ROADS


class TransportChecks(unittest.TestCase):
    def check(self, path, good, *damaged):
        label, predicate = CHECKS[path]
        self.assertTrue(predicate(good), path)
        with patch.dict(import_checks.CHECKS, CHECKS):
            for i, doc in enumerate(damaged):
                with self.subTest(path=path, damaged=i):
                    issues = import_checks.check_import(path.split('/')[0], 'https://coolcode.ca/' + path, doc)
                    self.assertEqual(issues, ['Check ' + label])

    def test_quarters_and_rounded_vehicle_percentages_preserve_foot_only_service(self):
        # Vehicle-equivalent figures can differ slightly after rounding in the PDF.
        vehicle = dict(name='Route', trips=10.5, capacity=700, carried=476, utilization=67.9, passengers=971)
        foot = dict(vehicle, capacity=0, carried=None, utilization=None)
        a = dict(end='2025-12-31', tripPage=4, paxPage=5, url='https://test/a', routes={'08':vehicle, '13':foot})
        b = dict(a, end='2026-03-31', url='https://test/b')
        doc = dict(start=a['end'], end=b['end'], quarters=[a,b], count=4)
        self.check('ferryrecord/data/edition.json', doc,
                   dict(doc, quarters=[a, dict(b, routes={'08':dict(vehicle, utilization=68.5), '13':foot})]),
                   dict(doc, quarters=[a, dict(b, routes={'08':vehicle, '13':dict(foot, carried=0)})]),
                   dict(doc, end='2026-06-30', quarters=[a, dict(b, end='2026-06-30')]),
                   dict(doc, count=3))

    def test_bridge_registry_id_and_evidence_survive_padded_ids_and_corrections(self):
        old = dict(release=2020, page=4, inError=None)
        recent = dict(release=2023, page=8, inError=False)
        a = dict(level='1', date='2019-09-07', rating=3, finalised=True, evidence=[old, recent])
        b = dict(a, rating=1, evidence=[recent])
        bridge = dict(id='HFX03B', registryId='HFX0003B', location=[44.8,-63.6], visits=[a,b])
        doc = dict(sources={'2020':'a', '2023':'b'}, start=2020, end=2023, bridges=[bridge], count=2)
        self.check('bridgeledger/data/edition.json', doc,
                   dict(doc, bridges=[dict(bridge, registryId='HFX003A')]),
                   dict(doc, bridges=[dict(bridge, location=[-63.6,44.8])]),
                   dict(doc, bridges=[dict(bridge, visits=[a,a])]),
                   dict(doc, bridges=[dict(bridge, visits=[a,dict(b, rating=4)])]),
                   dict(doc, bridges=[dict(bridge, visits=[a,dict(b, evidence=[dict(recent, release=2024)])])]),
                   dict(doc, count=3))

    def test_crashes_use_their_municipality_and_correct_intervention_year(self):
        sites = {'Main':[[1,1],[0,0],[3,2]]}
        locations = {'Main':[[49.2,-122.8]]}
        area = dict(example='Main', sites=sites, locations=locations)
        profile = dict(path='junctions/main/', year=2024, pairedYears=[2023,2025])
        doc = dict(sites=sites, locations=locations, areas={'second':area}, years=[2023,2024,2025],
                   start='2023', end='2025', count=2, projects={'Main':dict(year=2024)},
                   projectProfiles={'Main':profile})
        self.check('crossingrecord/data/edition.json', doc, dict(doc, count=1),
                   dict(doc, areas={'second':dict(area, sites={'Main':[[1,1],[0,1],[3,1]]})}),
                   dict(doc, locations={'Wrong':locations['Main']}),
                   dict(doc, sites={'Main':[[1,1],[3,2]]}),
                   dict(doc, projectProfiles={'Main':dict(profile, pairedYears=[2024,2025])}))

    def test_canadian_sites_can_change_between_downloads_but_not_within_one_csv(self):
        a,b,c = '2023-24','2024-25','2025-26'
        sites = {'One':{a:0,b:'UR'},'Two':{a:'Blank',b:12,c:'TC'}}
        doc = dict(start=a, end=c, coverageStart='2023-04-01', coverageEnd='2026-03-31',
                   years=[a,b,c], sources={a:'https://test/x',b:'https://test/x',c:'https://test/y'},
                   sites=sites, count=2)
        self.check('parkvisits/data/edition.json', doc,
                   dict(doc, sites=dict(sites, One={a:0,c:'UR'})),
                   dict(doc, sites=dict(sites, One={a:0,b:'-'})),
                   dict(doc, years=[a,'2024-26',c]), dict(doc, coverageEnd='2025-03-31'),
                   dict(doc, sources={a:'https://test/x',b:'https://test/x',
                                      c:'https://test/parks-canada-attendance-2024_25.csv'}),
                   dict(doc, count=3))

    def test_fiscal_comparison_preserves_partial_year_and_facility_identity(self):
        listing = dict(id='1', name='A', kind='Campground', reserve=False, units=0)
        other = dict(listing, id='2')
        months = {'2022-23':[0]*12, '2024-25':[1]*10+[None]*2}
        park = dict(months=months, listings=[listing,other])
        stay = dict(site='Area', label='Camp', url='https://parks.canada.ca/pn-np/ab/demo')
        doc = dict(parks={'A':park}, canada={'Area':[stay]}, checked='2025-05-02', exported='2025-05-01', count=1,
                   end='2022-23', listings=2)
        self.check('parkvisits/data/international.json', doc,
                   dict(doc, parks={'A':dict(park, listings=[listing,listing])}),
                   dict(doc, parks={'A':dict(park, months={'2022-23':[1]*11})}),
                   dict(doc, parks={'A':dict(park, months={'2022-23':[False]*12})}),
                   dict(doc, canada={'Area':[stay,stay]}),
                   dict(doc, end='2024-25'), dict(doc, listings=1))

    def test_requests_join_custom_fields_to_their_own_week_and_community(self):
        row = [24,'ROW Litter','Dartmouth','2026-11-30','CLOSED',0,True,['Type of Litter/Issue'],False,['Tires']]
        old = [23,*row[1:3],'2025-04-02','OPEN',None,False,[],False,[]]
        first = dict(start='2025-04-01', end='2025-04-07', rows=[old])
        last = dict(start='2026-11-30', end='2026-12-06', rows=[row])
        shape = dict(type='Polygon', coordinates=[[[0,0],[1,1],[1,0],[0,0]]])
        doc = dict(periods=[first,last], count=2, sourceThrough='2026-12-13', communities={'Dartmouth':shape})
        self.check('streetworkdiary/data/requests.json', doc,
                   dict(doc, periods=[last]),
                   dict(doc, periods=[first,dict(last, rows=[[23,*row[1:]]])]),
                   dict(doc, periods=[first,dict(last, rows=[row[:7]+[[],False,['Tires']]])]),
                   dict(doc, periods=[dict(first,rows=[row]),dict(last,rows=[old])]),
                   dict(doc, sourceThrough='2026-12-14'), dict(doc, communities={'Bedford':shape}))

    def test_air_pair_counts_the_intersection_of_hours_once_per_station(self):
        series = [0]+[None]*167
        query = ('https://example.com/?latitude=49&longitude=-122&hourly=pm2_5&timezone=GMT'
                 '&start_date=2026-03-01&end_date=2026-03-07')
        summary = dict(hourlyDifferences=series, week=dict(count=1), days=[
            dict(date=f'2026-03-0{i+1}', count=int(i == 0)) for i in range(7)])
        optional = dict(status='available', byInstrument={'A':summary,'B':summary})
        window = dict(openweather=optional, startUtc='2026-03-01T00:00Z', endUtcExclusive='2026-03-08T00:00Z',
                      cams=series, monitor={'A':series, 'B':series}, camsRequest=query)
        station = dict(stationId='123', lastSourceHour='2026-03-07T23:00Z', lat=49, lon=-122, windows=[window])
        catalog = dict(pairedHours=2, langleyLatest='2026-03-07', lakeMajorLatest='2026-03-07', retrieved='2026-03-08')
        doc = dict(asOf='2026-03-08T00:20Z', unit='µg/m³', catalog=catalog,
                   stations={'langley':station, 'lake-major':dict(station, stationId='456')})
        def changed(**fields):
            return dict(doc, stations=dict(doc['stations'], langley=dict(station, windows=[dict(window, **fields)])))
        bad = deepcopy(optional)
        bad['byInstrument']['A']['days'][0]['count'] = 0
        self.check('airpair/data/pairs.json', doc, changed(openweather=bad), changed(cams=series[::-1]), changed(cams=series[:-1]),
                   changed(camsRequest=query.replace('-122','-63')), changed(endUtcExclusive='2026-03-07T23:00Z'),
                   dict(doc, catalog=dict(catalog, pairedHours=4)))

    def test_rail_points_are_keyed_to_province_and_map_coverage_is_national(self):
        bc = dict(code='BC', count=2, mapped=1, file='bc.json', points='bc-points.json')
        on = dict(code='ON', count=3, mapped=3, file='on.json', points='on-points.json')
        doc = dict(groups=[bc,on], count=5, checked_at='2026-05-01T23:00:00Z', retrieved='2026-05-01',
                   edition='Transport Canada 2023 inventory', source_sha256='0'*64,
                   download='https://test/en-grade-crossing-inventory-2023-update.csv')
        self.check('railcrossings/data/index.json', doc,
                   dict(doc, groups=[dict(bc, points=on['points']),on]),
                   dict(doc, groups=[dict(bc, mapped=3),dict(on, mapped=1)]),
                   dict(doc, groups=[bc,dict(on, mapped=2)]), dict(doc, edition='Transport Canada 2024 inventory'))
        rechecked = dict(doc, checked_at='2026-05-16T15:26:27+00:00')
        self.check('railcrossings/data/index.json', rechecked,
                   dict(rechecked, retrieved='2026-05-17'),
                   dict(rechecked, retrieved='invalid'),
                   dict(rechecked, checked_at='2026-05-16T15:26:27'),
                   dict(rechecked, source_sha256='bad'))

    def test_capture_indexes_allow_unchanged_events_but_reconcile_filename_and_source(self):
        for province, origin in ROADS.items():
            source = 'https://test/' + origin + '/FeatureServer' if province else origin
            def sample(hour):
                return dict(capturedAt=f'2026-04-02T{hour}:00:00Z', sha256='a'*64, count=12,
                            file=f'20260402T{hour}0000Z-aaaaaaaa.json',scope=dict(source=source))
            a,b = sample(12),sample(11)
            doc = dict(schemaVersion=1, retentionCaptures=2, captures=[a,b])
            self.check('roadpulse/data/' + province + 'index.json', doc,
                       dict(doc, captures=[a,dict(b, count=13)]), dict(doc, captures=[a,dict(b, sha256='b'*64)]),
                       dict(doc, captures=[b,a]), dict(doc, captures=[a,dict(b, scope=dict(source='https://test/wrong'))]),
                       dict(doc, retentionCaptures=1))

    def test_traffic_references_use_the_union_of_retained_routes(self):
        times = {str(k):[1730800100,0,None] for k in range(20)}
        waits = {str(k):[1730800100,0] for k in range(4)}
        a = dict(checked='2025-01-01T09:00:00Z', times=times, waits=waits)
        b = dict(a, checked='2025-01-01T08:00:00Z', times={**times,'20':[None,None,None]})
        routes = {key:['City','Road',5.5,'005'] for key in b['times']}
        doc = dict(checked=a['checked'], samples=[a,b], routes=routes, crossings={key:['',''] for key in waits})
        bad_route = deepcopy(doc)
        bad_route['samples'][1]['times']['20'] = [1730800100,1441,None]
        self.check('roadpulse/data/wa/archive.json', doc, bad_route,
                   dict(doc, routes={key:routes[key] for key in times}), dict(doc, samples=[b,a]),
                   dict(doc, samples=[dict(a, waits={k:[None,0] for k in waits}), b]))
