import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from latest_public import SOURCES


class PublicDevelopments(unittest.TestCase):
    def get(self, tool, files):
        rows = list(SOURCES[tool](files.__getitem__))
        for r in rows:
            self.assertEqual(set(r), set('key when kind title detail url source publisher weight'.split()))
            self.assertTrue(r['url'].startswith('/'+tool+'/'))
            self.assertTrue(r['source'].startswith('https://'))
            self.assertIn(r['weight'], range(1,6))
        return rows

    def test_canadian_updates_group_distinct_identifiers(self):
        item = dict(title='Example security advisory (AV1)', serial='AV1', path='/en/test',
                    type='Advisory', updated='2026-12-02', cves=['CVE-A'], matched=['CVE-A'])
        rows = self.get('exploitgraveyard', {'exploitgraveyard/data/canada.json':
            dict(checked='2026-12-04', notices=[item,dict(item,serial='AV2',cves=['CVE-A','CVE-B'],matched=[])])})
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['when'],'2026-12-02')
        self.assertIn('1 of the 2',rows[0]['detail'])
        self.assertIn('?ca=AV1',rows[0]['url'])

    def test_catalogue_addition_uses_added_date_and_prioritizes_known_reports(self):
        item = dict(id='CVE-2026-1234',added='2026-12-01',vendor='Example',product='Backup',ransomware='Known')
        rows = self.get('patchsignal',{'patchsignal/kev.json':
            dict(built='2026-12-04',rows=[item,dict(item,id='CVE-2026-1235',ransomware='Unknown')])})
        self.assertEqual(rows[0]['when'],item['added'])
        self.assertIn('#cve='+item['id'],rows[0]['url'])
        self.assertIn('2 vulnerabilities',rows[0]['detail'])

    def test_privacy_uses_publication_and_groups_overviews(self):
        r = dict(id='2026-001',title='Report',kind='Finding',url='https://www.priv.gc.ca/one/',
                 published='2026-11-30',findingDate='2026-10-01')
        rows = self.get('pipeda-findings',{'pipeda-findings/data/index.json':
            dict(retrieved='2026-12-04',records=[r,dict(r,title='Overview',url=r['url']+'overview/'),
                dict(r,id='',title='Compliance Letter to the OPC by Example (“Example”)',
                     kind='Compliance letter',url='https://www.priv.gc.ca/letter/',findingDate='')])})
        self.assertEqual(len(rows),2)
        self.assertTrue(all(x['when']==r['published'] for x in rows))
        self.assertTrue(any('2026-10-01' in x['detail'] for x in rows))
        self.assertTrue(any('q=Example&' in x['url'] for x in rows))

    def test_cabinet_approval_pins_capture_but_uses_order_date(self):
        r = dict(order='2026-123',title='Order amending Schedule 1',date='2026-11-25',
                 summary='Order amending Schedule 1 in order to add a highway project.',
                 source_url='https://orders-in-council.canada.ca/test')
        data = dict(captured_at='2026-11-30T00:00:00Z',records=[r,dict(r,title='Appointment of a judge',order='2026-124')])
        item, = self.get('oicdiary',{'oicdiary/data/current.json':data})
        self.assertEqual(item['when'],r['date'])
        self.assertIn('highway',item['title'])
        self.assertEqual(parse_qs(urlsplit(item['url']).fragment),dict(order=[r['order']],at=[data['captured_at']]))

    def test_incident_duration_excludes_maintenance_and_caps_utc_day(self):
        stamp='2026-12-04T16:00:00Z'
        r=dict(kind='incident',id='one',name='Service interrupted',url='https://example.org/incident',
               started_at='2026-12-03T23:00:00-05:00',resolved_at='2026-12-04T05:30:00Z',impact='major')
        data=dict(captured_at=stamp,providers=[dict(id='example',name='Example',events=[
            r,dict(r,id='two',kind='maintenance'),dict(r,id='three'),dict(r,id='four',impact='minor')])])
        rows=self.get('statusledger',{'statusledger/data/index.json':dict(captures=[dict(file='20261204T160000Z.json')]),
                                      'statusledger/data/20261204T160000Z.json':data})
        self.assertEqual(len(rows),2)
        for item in rows:
            self.assertIn('1 h 30 min',item['detail'])
            self.assertIn('05:30:00',item['when'])
            self.assertIn('report=example%3Aincident%3A',item['url'])

    def test_tender_changes_require_distinct_valid_closings_and_persistent_observation(self):
        r=dict(ref='A/B',title='Fibre service',published='2026-11-20',buyer='Agency',
               previous_close='2026-12-23T14:00:00',closed='2026-12-16T14:00:00')
        data=dict(checked_at='2026-12-10T17:00:00Z',previous_source_modified_at='2026-12-03T11:20:22Z',
                  changes_observed_at='2026-12-04T17:28:01Z',notices=[r,dict(r,ref='B',previous_close=''),
                  dict(r,ref='C',previous_close=r['closed']),dict(r,ref='D',previous_close='2026-12-15T14:00:00')])
        files={'bidwindow/data/notices.json':data}
        publication,change=self.get('bidwindow',files)
        self.assertEqual(publication['when'],r['published'])
        self.assertTrue(change['when'].startswith('2026-12-04T17:28:01'))
        self.assertIn('2 changed deadlines',change['title'])
        self.assertIn('ref=A%2FB#matches',change['url'])
        del data['changes_observed_at']
        self.assertEqual(self.get('bidwindow',files),[publication])
        data['changes_observed_at']='2026-12-04T17:28:01Z'
        data['notices']=[dict(r,previous_close=r['closed'])]
        self.assertEqual(len(self.get('bidwindow',files)),1)


if __name__=='__main__':
    unittest.main()
