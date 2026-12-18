"""The new and damaged examples have the same record count."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from index_checks import CROPS, PACKAGES, expenses, harvest, licences, rule
from integrity_monitor import CATALOGUE_URL, run


def city():
    feeds = ['business-licences', 'business-licences-2013-to-2024', 'business-licences-1997-to-2012']
    return dict(streets=[[s, sha256(s.encode()).hexdigest()[:2], n] for s,n in [('MAIN',5),('HASTINGS',4)]],
                totals={'2025':7,'2026':2},
                urls=['https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/'+x+'/exports/csv' for x in feeds])


class IndexChecks(unittest.TestCase):
    def test_breach_search_index_matches_the_publication(self):
        root = 'https://coolcode.ca/breachledger/data/'
        href, _, check = rule('breachledger', root+'status.json')
        self.assertEqual(href, root+'latest.json')
        rows = [dict(id=k, url='https://cybersecuritynews.ca/breaches/'+k,
                     disclosed='2026-12-01', record_updated='2026-12-02', users_affected=n)
                for k, n in [('one', 0), ('two', None)]]
        def stamp(records):
            return sha256(json.dumps(records, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        status = dict(count=2, unknownCount=1, firstDisclosure='2026-12-01', lastDisclosure='2026-12-01',
                      sourceDate='2026-12-02', recordsSha256=stamp(rows))
        index = dict(status, records=rows)
        self.assertTrue(check(status, index))
        swap = [dict(rows[0], users_affected=None), dict(rows[1], users_affected=0)]
        self.assertFalse(check(status, dict(index, records=swap, recordsSha256=stamp(swap))))
        wrong_url = [dict(rows[0], url=rows[1]['url']), rows[1]]
        self.assertFalse(check(dict(status, recordsSha256=stamp(wrong_url)),
                               dict(index, records=wrong_url, recordsSha256=stamp(wrong_url))))
        self.assertFalse(check(dict(status, unknownCount=0), index))

    def test_swapped_file_groups_and_overlapping_source_order(self):
        d=city()
        status=dict(records=9,streets=2)
        self.assertEqual(licences(status,d),['2025','2026'])
        with self.assertRaises(ValueError):
            licences(status,dict(d,urls=d['urls'][::-1]))
        with self.assertRaises(ValueError):
            licences(status,dict(d,totals={'2025':9,'2026':2}))
        a,b=d['streets']
        a[1],b[1]=b[1],a[1]
        with self.assertRaises(ValueError):
            licences(status,d)

    def test_crops_join_within_source_and_respect_possible_place_years(self):
        # IDs may legitimately repeat across two different sources.
        d={k:dict(places={'1':['Test',True]},first=2023,last=2025,records=3,
                  edition='2025-11-20', sha256='c'*64, url=url,
                  crops=[dict(id='6',name='Test',first=2023,last=2025,count=3)]) for k,url in CROPS.items()}
        self.assertEqual(harvest({'records':6},d),['ca-6','fao-6'])
        with self.assertRaises(ValueError):
            harvest({'records':6},dict(d,ca=d['fao']))
        d['fao']['crops'][0]['first']=d['fao']['first']=2024
        with self.assertRaises(ValueError):
            harvest({'records':6},d)

    def test_expenses_exclude_known_omissions_and_distinguish_categories(self):
        sources={}
        for kind,key in PACKAGES.items():
            sources[kind]=dict(years={'2024':4,'2025':9},omitted_before_start=7,consolidated_padded_refs=2,
                url='https://open.canada.ca/data/en/dataset/'+key,
                csv=f'https://open.canada.ca/data/dataset/{key}/resource/{key}/download/{kind}q.csv')
        d=dict(sources=sources,orgs={'test':'Agency'},first_year=2003)
        self.assertEqual(len(expenses({'count':26},d)),4)
        with self.assertRaises(ValueError):
            expenses({'count':44},d)
        sources['travel']['csv']=sources['hospitality']['csv']
        with self.assertRaises(ValueError):
            expenses({'count':26},d)

    def test_identity_loss_and_read_error_hold_last_verified_years(self):
        root='https://coolcode.ca/licencestreets/data/'
        p=dict(label='Years',url=root+'status.json',path=['checked'],count_at={'path':['records'],'unit':'rows'},
               value='2026-12-12',count=9)
        tool=dict(id='licencestreets',access='browser',source='x',title='Licences',url='/licencestreets/',
                  data_info=dict(mode='snapshot',probes=[p]))
        files={CATALOGUE_URL:[tool],root+'status.json':dict(checked='2026-12-15',records=9,streets=2),root+'index.json':city()}
        def read(url):
            if url not in files:raise TimeoutError()
            return deepcopy(files[url])
        def scan(old=None):
            return run([tool],'2026-12-15T22:00:00Z',old,fetch=read)
        def field(d):
            return d['tools'][0]['checks'][0]
        first=scan()
        self.assertEqual(field(first)['index_keys'],['2025','2026'])
        files[root+'index.json']['totals']={'2026':7,'2027':2}
        bad=scan(first)
        self.assertIn('disappeared',field(bad)['issues'][0])
        del files[root+'index.json']
        failed=scan(bad)
        self.assertEqual(field(failed)['index_keys'],field(first)['index_keys'])
        self.assertIn('downloaded',field(failed)['issues'][0])
        files[root+'index.json']=city()
        self.assertEqual(len(scan(failed)['recovered']),1)


    @patch('integrity_monitor.sleep')
    def test_companion_retry_requires_time_and_valid_data(self, wait):
        root='https://coolcode.ca/licencestreets/data/'
        probe=dict(label='Years',url=root+'status.json',path=['checked'],value='2026-12-12')
        tool=dict(id='licencestreets',access='browser',source='x',title='Licences',url='/licencestreets/',
                  data_info=dict(mode='snapshot',probes=[probe]))
        def scan(error, *, budget=360, second=None):
            calls=[]
            def read(url):
                if url == CATALOGUE_URL: return [tool]
                if url == probe['url']: return dict(checked='2026-12-15',records=9,streets=2)
                self.assertEqual(url,root+'index.json')
                calls.append(url)
                if len(calls)==1: raise error
                return city() if second is None else second
            check=run([tool],'2026-12-15T22:00:00Z',fetch=read,budget=budget)['tools'][0]['checks'][0]
            return len(calls),check
        def http(code, headers=None):
            return HTTPError(root,code,'sensitive error',headers,None)
        for err in (TimeoutError(),URLError(ConnectionResetError()),http(502),http(503),http(504)):
            n, check=scan(err)
            self.assertEqual(n,2)
            self.assertIn('second attempt',check['notice'])
            self.assertEqual(check['index_keys'],['2025','2026'])
            self.assertNotIn('issues',check)
        for err in (http(403),http(404),http(429),http(503,{'Retry-After':'60'}),ValueError('sensitive error')):
            n, check=scan(err)
            self.assertEqual(n,1)
            self.assertIn('issues',check)
            self.assertNotIn('sensitive error',str(check))
        self.assertEqual(scan(TimeoutError(),budget=4)[0],1)
        n, check=scan(TimeoutError(),second={})
        self.assertEqual(n,2)
        self.assertIn('issues',check)
        self.assertEqual(check['baseline'][0],'2026-12-12')
