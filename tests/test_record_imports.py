"""A damaged file can have precisely the expected number of rows."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from import_checks import check_import, import_rule
from record_imports import WEATHER, MEMBER_INDEX, SERIES


class RecordChecks(unittest.TestCase):
    def examples(self, path, good, *bad):
        slug = path.split('/')[0]
        url = 'https://coolcode.ca/' + path
        self.assertIsNotNone(import_rule(slug, url))
        self.assertEqual(check_import(slug, url, good), [])
        for i, changed in enumerate(bad):
            with self.subTest(path=path, i=i):
                self.assertTrue(check_import(slug, url, changed))

    def test_snapshots_use_the_right_instant_and_order(self):
        for tool, prefix in [('statusledger',''), ('malwarelineage','captures/')]:
            rows = [dict(captured_at='2026-11-03T07:08:09Z', file=prefix+'20261103T070809Z.json', records=50),
                    dict(captured_at='2026-11-03T06:08:09Z', file=prefix+'20261103T060809Z.json', records=50)]
            good = dict(captures=rows,retention_captures=5)
            self.examples(tool+'/data/index.json', good, dict(good,captures=rows[::-1]),
                          dict(good,captures=[rows[0],rows[0]]),
                          dict(good,captures=[rows[0],dict(rows[1],file=rows[0]['file'])]))

    def test_filing_link_and_latest_are_separate_checks(self):
        a = dict(path='history/2026-12-10T010405Z.json',label='2026-12-10T010405Z')
        b = dict(path='history/2026-12-09T010405Z.json',label='2026-12-09T010405Z')
        good = dict(captures=[a,b],latest=a['path'])
        self.examples('filingdelta/data/index.json',good,dict(good,latest=b['path']),
                      dict(good,captures=[a,dict(b,label=a['label'])]))

    def test_record_can_belong_to_several_searches(self):
        groups = [dict(id=i,included=1,returned=1,totalMatches=12) for i in ['a','b']]
        r = dict(id='/a/7',europeana='https://www.europeana.eu/item/a/7',collections=['a','b'])
        doc = dict(collections=groups,records=[r],requests=2,rowsPerCollection=60)
        self.examples('townheritage/data/europeana.json',doc,
                      dict(doc,records=[dict(r,collections=['a','a'])]),
                      dict(doc,records=[dict(r,collections=['a'])]),
                      dict(doc,records=[dict(r,id='/a/8')]))

    def test_shared_recall_file_uses_the_correct_make(self):
        url = 'https://coolcode.ca/'+MEMBER_INDEX
        rows = [dict(make=m,file=sha256(m.encode()).hexdigest()[:16]+'.json',count=5) for m in ['A','B']]
        data = dict(makes=rows,campaigns_by_make=10)
        self.assertFalse(check_import('noticegarage',url,data))
        rows[0]['file'],rows[1]['file'] = rows[1]['file'],rows[0]['file']
        self.assertTrue(check_import('noticegarage',url,data))
        self.assertFalse(check_import('other',url,data))

    def test_year_and_parcel_must_match_the_record_link(self):
        pid='014-570-505'
        rows=[]
        for year in ['2024','2025']:
            url='https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/property-tax-report/records?'
            url+=urlencode({'where':f"pid='{pid}' and tax_assessment_year='{year}'"})
            rows.append(dict(year=year,source=url,land=3,improvements=0))
        good=dict(pid=pid,folio='670170070000',heritage=dict(id='1697'),years=rows)
        self.examples('addresschronicle/data/city-hall.json',good,
                      dict(good,folio='670170070001'),dict(good,years=[rows[0],dict(rows[1],source=rows[0]['source'])]))

    def test_weather_endpoints_match_their_roles(self):
        rows = [dict(name=name,sha256='a'*64,records=844,status='ok',
                     url='https://api.weather.gc.ca/collections/'+path) for name,path in WEATHER.items()]
        bad = deepcopy(rows)
        bad[1]['url'],bad[2]['url'] = bad[2]['url'],bad[1]['url']
        self.examples('weatherwindow/data/source-health.json',dict(checks=rows),dict(checks=bad),
                      dict(checks=[dict(rows[0],records=True),*rows[1:]]))

    def test_cpi_recalculated_by_exact_date_and_vector(self):
        items=[]
        for name, (code, transform) in SERIES.items():
            s=dict(id=name, transform=transform, source_unit=1)
            if type(code) is int:
                s.update(provider='statcan',table=8,scalar=0,vector=code,frequency='Monthly',
                         metadata=dict(vectorId=code,productId=8,scalarFactorCode=0,memberUomCode=1,frequencyCode=6),
                         source_url='https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=801',
                         points=[dict(date='2025-04',value=1)])
            else:
                s.update(provider='valet',series=code,metadata=dict(metadata=dict(unit=1)),
                         source_url='https://www.bankofcanada.ca/valet/series/'+code, points=[dict(date='2025-04-02',value=2)])
            if name=='inflation':
                s['points']=[dict(date='2024-03',index_value=100,value=None), dict(date='2025-03',index_value=105,value=5),
                             dict(date='2025-04',index_value=105,value=None)]
            items.append(s)
        good=dict(series=items)
        a,b,c = (deepcopy(good) for _ in range(3))
        a['series'][0]['points'][1]['value']=0
        b['series'][0]['points'][2]['value']=5
        c['series'][1]['id'],c['series'][2]['id']=c['series'][2]['id'],c['series'][1]['id']
        self.examples('canadaboard/data/snapshot.json',good,a,b,c)

    def test_breach_totals_and_regulator_status(self):
        now = '2026-12-17T21:00:00Z'
        earlier = '2026-12-16T21:00:00Z'
        delta = dict(initial=False, added=1, revised=1, removed=0)
        doc = dict(count=3, knownCount=2, unknownCount=1, sourceCount=3, sourceUnknownCount=1,
                   firstDisclosure='2021-01-01', lastDisclosure='2026-10-01', sourceDate='2026-12-16',
                   csvSha256='a'*64, recordsSha256='b'*64, checkedAt=now, delta=delta,
                   opcStatus='current', opcCheckedAt=now, opcCount=2)
        path = 'breachledger/data/status.json'
        self.examples(path, doc, dict(doc, unknownCount=True), dict(doc, knownCount=3),
                      dict(doc, knownCount=3, unknownCount=0), dict(doc, sourceCount=2),
                      dict(doc, sourceDate='2026-09-01'), dict(doc, sourceDate='2026-12-19'),
                      dict(doc, delta=dict(delta, revised=3)), dict(doc, opcCheckedAt=earlier),
                      dict(doc, delta=dict(delta, initial=True)), dict(doc, csvSha256=''))
        for status, timestamp, n in [('retained', earlier, 2), ('unavailable', None, 0)]:
            warning = dict(doc, opcStatus=status, opcCheckedAt=timestamp, opcCount=n)
            issues = check_import('breachledger', 'https://coolcode.ca/' + path, warning)
            self.assertIn('Privacy Commissioner', issues[0])

    def test_tribunal_dates_in_eastern_time_and_source_outages(self):
        now='2026-12-14T12:00:00Z'
        notice=dict(case='12',startAt='2026-12-16T04:30:00Z',endAt='2026-12-16T05:00:00Z',
                    start='2026-12-15',end='2026-12-16',url='https://qc.ca/')
        direct=dict(checkedAt=now,lastVerifiedAt=now)
        good=dict(checkedAt=now,feeds=[dict(source='A',url='https://example.org/news',state='ok',lastVerifiedAt=now)],
                  porter=dict(direct,state='notice'), westjet=dict(direct,state='direct'),postmasters=dict(direct,state='deadline'),
                  quebec=dict(state='ok',url=notice['url'],notices=[notice]),headlines=[])
        bad=deepcopy(good)
        bad['quebec']['notices'][0]['start']='2026-12-16'
        self.examples('strikewatch/data/status.json',dict(good,porter=dict(direct,state='tentative')),
                      dict(good,westjet=dict(direct,state='tentative')),
                      dict(good,porter=dict(direct,state='tentative',lastVerifiedAt=None)))
        self.examples('strikewatch/data/status.json',dict(good,postmasters=dict(direct,state='ratified')),
                      dict(good,postmasters=dict(direct,state='ratified',lastVerifiedAt=None)),
                      dict(good,postmasters=dict(direct,state='changed')),
                      dict(good,postmasters=dict(direct,state='signed')))
        self.examples('strikewatch/data/status.json',good,bad,
                      dict(good,porter=dict(direct,state='changed')),dict(good,porter=dict(direct,state='unavailable')))
        url = 'https://coolcode.ca/strikewatch/data/status.json'
        denied = dict(direct, state='unavailable', httpStatus=403, lastVerifiedAt=None)
        self.assertEqual(check_import('strikewatch', url, dict(good, porter=denied)),
                         ['Porter pilots · Direct source returned HTTP 403.'])
        for invalid in [dict(denied, httpStatus='provider message'), dict(denied, httpStatus=200),
                        dict(denied, httpStatus=600), dict(direct, state='tentative', httpStatus=503)]:
            self.assertTrue(check_import('strikewatch', url, dict(good, porter=invalid))[0].startswith('Check '))

    def test_listing_gap_separate_from_broken_hash(self):
        row=dict(id='oic-75',date='2025-12-01',year='2025',listing_date='2025-12-01',date_basis='listing date')
        digest=sha256(json.dumps([row],sort_keys=True,separators=(',',':')).encode()).hexdigest()
        doc=dict(records=[row],captured_at='2026-12-11T00:00:00Z',checked_at='2026-12-12T00:00:00Z',
                 records_sha256=digest,source_reported_count=2,coverage_complete=False)
        url='https://coolcode.ca/atipdecisions/data/current.json'
        self.assertIn('repeated listings',check_import('atipdecisions',url,doc)[0])
        doc['records_sha256']='0'*64
        self.assertTrue(check_import('atipdecisions',url,doc)[0].startswith('Check '))
