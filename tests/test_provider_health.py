import json
from datetime import datetime,timedelta,timezone
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import provider_health as h
import verification as v

class ProviderTests(unittest.TestCase):
    spec=h.MANIFEST[0]
    now=datetime(2026,12,19,8,0,tzinfo=timezone.utc)
    def sample(self,status='ok',delta=0,old=None,spec=None,**extra):
        spec=spec or self.spec
        at=(self.now+timedelta(hours=delta)).isoformat()
        r=dict(status=status,key=spec[2],checkedAt=at,lastSuccessAt=at if status=='ok' else None)
        r.update(extra)
        return h.normalize(spec,[r],old or {},self.now)

    def test_dedicated_destinations(self):
        self.assertEqual(len(set(s[2] for s in h.MANIFEST)),16)
        paths=[]
        rows=h.observe(fetch=lambda path:paths.append(path),now=self.now)
        self.assertEqual(len(set(paths)),8)
        self.assertTrue(all(r['status']=='unreadable' for r in rows))

    def test_unavailable_does_not_suppress_rejection(self):
        good=self.sample(delta=-3)
        bad=self.sample('rejected',-2,good)
        self.assertEqual(self.sample('upstream',-1,bad)['blocked'],'rejected')
        missing=h.normalize(self.spec,None,bad,self.now)
        self.assertEqual(missing['state'],'failed')
        self.assertEqual(missing['blocked'],'rejected')
        self.assertEqual(missing['lastSuccessAt'],good['checkedAt'])
        self.assertEqual(self.sample(delta=-3,old=missing)['status'],'rollback')
        self.assertEqual(self.sample(delta=-2,old=missing)['state'],'failed')
        self.assertEqual(self.sample(old=missing)['state'],'pass')

    def test_uncertain_success_and_safe_projection(self):
        for r in [self.sample(checkedAt='not a date'),self.sample(delta=2),self.sample(lastSuccessAt=None),
                  self.sample(status='sensitive upstream details'),self.sample(status={}),self.sample(checkedAt=None)]:
            self.assertEqual(r['status'],'unreadable')
            self.assertNotIn('sensitive',json.dumps(r))
        for status in h.ERR:
            r=self.sample(status,details='private',snippet='private',url='private')
            self.assertEqual(r['state'],'failed')
            self.assertNotIn('private',json.dumps(r))
        s=self.sample()
        self.assertEqual(h.normalize(self.spec,[s,s],{},self.now)['status'],'unreadable')
        self.assertEqual(self.sample(delta=-5)['status'],'stale')

    def test_initial_setup_differs_from_regression(self):
        spec=h.MANIFEST[10]
        self.assertEqual(self.sample('missing',spec=spec,checkedAt=None)['status'],'setup')
        old=self.sample(spec=spec,delta=-2)
        self.assertEqual(self.sample('missing',spec=spec,old=old,checkedAt=None)['state'],'failed')
        self.assertEqual(self.sample('missing',spec=h.MANIFEST[-1])['status'],'optional')
        self.assertEqual(self.sample('missing')['state'],'failed')
        pending=self.sample('pending',spec=spec,checkedAt=None)
        later=h.normalize(spec,[pending],pending,self.now+timedelta(hours=20))
        self.assertEqual(later['status'],'stale')

    def test_survives_seven_days_until_new_good_response(self):
        old=None
        for hours,status in [(0,'rejected'),(24,'rejected'),(72,'rejected'),(170,'rejected'),(171,'ok')]:
            self.now=self.__class__.now+timedelta(hours=hours)
            report={'checked_at':self.now.isoformat()}
            old=v.assess([{'id':self.spec[0],'access':'browser','url':'/transitreceipt/'}],report,self.now,{},{},{},old,
                         credentials=[self.sample(status)])
            if hours==170:
                self.assertEqual(old['open'][0]['tier'],3)
                self.assertEqual(old['tools'][self.spec[0]]['source'],'failed')
        self.assertFalse(old['open'])
        self.assertEqual(old['recovered'][0]['key'],'api/'+self.spec[2])
