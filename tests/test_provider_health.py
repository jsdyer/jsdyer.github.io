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

    def test_matching_coverage_is_allowlisted(self):
        spec=['exportneighbours','WTO Time Series','WTO_API_KEY',48,'github']
        self.assertEqual(self.sample('invalid',spec=spec,reason='old_series')['reason'],'old_series')
        for status, reason in [('rejected','old_series'),('invalid','unknown'),('invalid',{})]:
            self.assertNotIn('reason',self.sample(status,spec=spec,reason=reason))

    def test_http_codes_only_on_matching_failures(self):
        self.assertEqual(self.sample('upstream',httpStatus=500)['httpStatus'],500)
        for code in ('500 token',None,False,399,600,[],{}):
            self.assertNotIn('httpStatus',self.sample('upstream',httpStatus=code))
        self.assertNotIn('httpStatus',self.sample('ok',httpStatus=503))
        self.assertNotIn('httpStatus',self.sample('upstream',delta=-1,old=self.sample(),httpStatus=503))

    def test_coarse_advisories_only(self):
        aemet=next(s for s in h.MANIFEST if s[2]=='AEMET_API_KEY')
        self.assertNotIn('expiryWindow',self.sample(expiryWindow='within7'))
        for value in ('2027-02-05','private',{},[]):
            self.assertNotIn('expiryWindow',self.sample(spec=aemet,expiryWindow=value))
        old=self.sample(spec=aemet,expiryWindow='within30')
        self.assertEqual(old['expiryWindow'],'within30')
        self.assertEqual(h.normalize(aemet,[],old,self.now)['expiryWindow'],'within30')

    def test_dedicated_destinations(self):
        self.assertEqual(len(set(s[2] for s in h.MANIFEST)),len(h.MANIFEST))
        self.assertEqual(len(h.MANIFEST),66)
        paths=[]
        rows=h.observe(fetch=lambda path:paths.append(path),now=self.now)
        self.assertEqual(len(set(paths)),24)
        self.assertEqual(len(paths),len(set(paths)))
        self.assertTrue(all(r['status']=='unreadable' for r in rows))

    def test_reference_searches_and_statistics_use_separate_receipts(self):
        for slug,key in [('courtclock','CANLII_API_KEY'),('commonslens','FREESOUND_API_KEY'),
                         ('namesforget','GEOAPIFY_API_KEY'),('datadrawer','BOT_STATS_TOKEN')]:
            spec=next(r for r in h.MANIFEST if r[2]==key)
            expected=(42,'github') if slug=='datadrawer' else (14,'reference')
            self.assertEqual((spec[0],spec[3],spec[4]),(slug,*expected))
            self.assertEqual(self.sample('rejected',spec=spec)['blocked'],'rejected')
            self.assertEqual(self.sample('upstream',spec=spec)['blocked'],'upstream')
            self.assertEqual(self.sample('ok',-expected[0]-1,spec=spec)['status'],'stale')
            self.assertIsNone(self.sample('pending',spec=spec)['lastSuccessAt'])
            self.assertEqual(self.sample('ok',spec=spec)['status'],'ok')

    def test_application_clients_have_independent_clocks_and_paired_checks(self):
        for service,slug,hours in [('MONTEVIDEO_BEACHES','beachsheet',42),
                                   ('MONTEVIDEO_TRANSPORT','transitreceipt',4),
                                   ('BARENTSWATCH','warningreplay',5)]:
            keys=[service+'_CLIENT_'+field for field in ['ID','SECRET']]
            specs=[s for s in h.MANIFEST if s[2] in keys]
            self.assertEqual([s[2] for s in specs],keys)
            self.assertEqual({(s[0],s[3],s[4]) for s in specs},{(slug,hours,'github')})
            at=self.now.isoformat()
            receipts=[dict(key=k,status='ok',checkedAt=at,lastSuccessAt=at) for k in keys]
            self.assertEqual(h.normalize(specs[0],receipts[:1],{},self.now)['status'],'unreadable')
            rows=[h.normalize(s,receipts,{},self.now) for s in specs]
            self.assertEqual([row['state'] for row in v.provider_checks(rows)],['pass'])
            self.assertEqual(h.normalize(specs[1],receipts,{},self.now+timedelta(hours=hours+1))['status'],'stale')
            receipts[1].update(status='rejected',lastSuccessAt=None)
            bad=[h.normalize(s,receipts,{},self.now) for s in specs]
            self.assertEqual([row['state'] for row in v.provider_checks(bad)],['failed'])

    def test_fuel_pair_and_separate_regional_products(self):
        now=self.now.isoformat()
        def healthy(key):
            return dict(key=key,checkedAt=now,lastSuccessAt=now,status='ok')
        def observe(keys):
            rows=h.observe(fetch=lambda url:[healthy(k) for k in keys],now=self.now)
            return {row['key']:row for row in rows}
        static='TRAFIKLAB_REGIONAL_STATIC_KEY'
        realtime='TRAFIKLAB_REGIONAL_RT_KEY'
        key='NSW_FUEL_API_KEY'
        secret='NSW_FUEL_API_SECRET'
        partial=observe([static,key])
        self.assertEqual(partial[static]['state'],'pass')
        for name in [realtime,key,secret]:
            self.assertNotEqual(partial[name]['state'],'pass')
        complete=observe([static,realtime,key,secret])
        for name in [static,realtime,key,secret]:
            self.assertEqual(complete[name]['state'],'pass')
            self.assertEqual(complete[name]['hours'],42)
        self.assertEqual(complete[key]['label'],complete[secret]['label'])
        self.assertNotEqual(complete[static]['label'],complete[realtime]['label'])

    def test_position_checks_use_separate_keys_and_expire_individually(self):
        keys={'AT_NZ_API_KEY','GOLEMIO_API_TOKEN','WMATA_API_KEY','TFNSW_API_KEY',
              'SPTRANS_API_TOKEN','TRAFIKLAB_REALTIME_API_KEY','IDFM_PRIM_API_KEY'}
        specs={s[2]:s for s in h.MANIFEST if s[2] in keys}
        self.assertEqual(set(specs),keys)
        self.assertEqual(len({s[1] for s in specs.values()}),len(keys))
        swiss=next(s for s in h.MANIFEST if s[2]=='SWISS_GTFS_RT_TOKEN')
        self.assertEqual(swiss[3:],[14,'mobility'])
        self.assertEqual(self.sample(spec=swiss,delta=-15)['status'],'stale')
        self.assertEqual(self.sample('rejected',spec=swiss)['status'],'rejected')
        for key,spec in specs.items():
            self.assertEqual(spec[0],'transitreceipt')
            self.assertEqual(spec[3:],[4,'github'])
            self.assertEqual(self.sample(spec=spec,delta=-4)['status'],'ok')
            self.assertEqual(self.sample(spec=spec,delta=-5)['status'],'stale')
            rows=[self.sample('rejected' if k==key else 'ok',spec=s) for k,s in specs.items()]
            self.assertEqual([r['key'] for r in v.provider_checks(rows) if r['state']=='failed'],[key])

    def test_transit_forecasts_fail_independently_and_age_on_their_own_cadences(self):
        products={'TRIMET_APP_ID':4, 'DIGITRANSIT_SUBSCRIPTION_KEY':4,
                  'TRAFIKLAB_SWEDEN3_STATIC_KEY':42, 'TRAFIKLAB_SWEDEN3_RT_KEY':42}
        specs={s[2]:s for s in h.MANIFEST if s[2] in products}
        self.assertEqual(set(specs),set(products))
        self.assertEqual({h.endpoint(s[0],s[4]) for s in specs.values()},
                         {'https://coolcode.ca/transitreceipt/api-health.json'})
        self.assertEqual(len({s[1] for s in specs.values()}),4)
        for key,hours in products.items():
            self.assertEqual(specs[key][3],hours)
            self.assertEqual(self.sample(spec=specs[key],delta=-hours)['status'],'ok')
            self.assertEqual(self.sample(spec=specs[key],delta=-hours-1)['status'],'stale')
            rows=[self.sample('rejected' if k==key else 'ok',spec=s) for k,s in specs.items()]
            checks=list(v.provider_checks(rows))
            self.assertEqual(len(checks),4)
            self.assertEqual([r['key'] for r in checks if r['state']=='failed'],[key])
            self.assertEqual(sum(r['state']=='pass' for r in checks),3)

    def test_independent_github_products_use_their_own_receipt_and_check_window(self):
        products={'BOT_RATES_TOKEN':('bankrates',96), 'BOT_FX_TOKEN':('fxreceipt',42),
                  'BCCH_API_TOKEN':('bankrates',96), 'TCMB_EVDS_API_KEY':('bankrates',96),
                  'IATI_API_KEY':('aidatlas',192), 'SOLAR_SYSTEM_API_KEY':('sciencearcade',216),
                  'AIRNOW_API_KEY':('airpair',42),'DATA_GOV_SG_API_KEY':('datasetexplorer',42),
                  'IFIXIT_API_KEY':('repairreceipt',42),'CINII_APP_ID':('researchledger',216)}
        specs={s[2]:s for s in h.MANIFEST if s[2] in products}
        self.assertEqual(set(specs),set(products))
        for key,(tool,hours) in products.items():
            with self.subTest(key=key):
                self.assertEqual(specs[key][3:], [hours,'github'])
                self.assertEqual(self.sample(spec=specs[key],delta=-hours)['status'],'ok')
                self.assertEqual(self.sample(spec=specs[key],delta=-hours-1)['status'],'stale')
                at=self.now.isoformat()
                docs={}
                for k,(slug,_) in products.items():
                    docs.setdefault(f'https://coolcode.ca/{slug}/api-health.json',[]).append(
                        dict(key=k,checkedAt=at,lastSuccessAt=None if k==key else at,
                             status='rejected' if k==key else 'ok'))
                rows=h.observe(fetch=docs.get,now=self.now)
                checks=list(v.provider_checks([r for r in rows if r['key'] in products]))
                self.assertEqual([(c['tool'],c['key']) for c in checks if c['state']=='failed'],[(tool,key)])
                self.assertEqual(sum(c['state']=='pass' for c in checks),len(products)-1)

    def test_air_pair_checks_remain_independent(self):
        keys={'AIRNOW_API_KEY','MOENV_API_KEY'}
        for failed in keys:
            payload=[dict(key=k,checkedAt=self.now.isoformat(),
                          lastSuccessAt=None if k==failed else self.now.isoformat(),
                          status='rejected' if k==failed else 'ok') for k in keys]
            paths=[]
            def fetch(path):
                if path=='https://coolcode.ca/airpair/api-health.json':
                    paths.append(path)
                    return payload
            rows=h.observe(fetch=fetch,now=self.now)
            self.assertEqual(len(paths),1)
            self.assertEqual({r['key']:r['status'] for r in rows if r['key'] in keys},
                             {k:'rejected' if k==failed else 'ok' for k in keys})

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
        spec=next(row for row in h.MANIFEST if row[2]=='SWEDAVIA_FLIGHTINFO_KEY')
        self.assertEqual(self.sample('missing',spec=spec,checkedAt=None)['status'],'setup')
        old=self.sample(spec=spec,delta=-2)
        self.assertEqual(self.sample('missing',spec=spec,old=old,checkedAt=None)['state'],'failed')
        self.assertEqual(self.sample('missing',spec=next(row for row in h.MANIFEST if row[2]=='OPENFIGI_API_KEY'))['status'],'optional')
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

    def test_one_incident_requires_two_matching_successes_to_clear(self):
        pair=[s for s in h.MANIFEST if s[2].startswith('RTE_')]
        self.assertEqual(len(pair),2)
        def at(hours):
            return (self.now+timedelta(hours=hours)).isoformat()
        def receipt(i,hours,status='ok'):
            return dict(key=pair[i][2],status=status,checkedAt=at(hours),
                        lastSuccessAt=at(hours if status=='ok' else -6))
        def check(rows,old=None):
            return [h.normalize(s,rows,(old or [{},{}])[i],self.now) for i,s in enumerate(pair)]
        def assess(rows,hours,previous=None):
            return v.assess([dict(id='gridpulse',access='browser',url='/gridpulse/')],
                     dict(checked_at=at(hours)),h.date(at(hours)),{},{},{},previous,credentials=rows)
        bad=check([receipt(i,-5,'rejected') for i in range(2)])
        report=assess(bad,-5)
        self.assertEqual(len(report['open']),1)
        self.assertIn('RTE_CLIENT_ID + RTE_CLIENT_SECRET',report['open'][0]['key'])
        for rows in [[receipt(0,-4)],[receipt(0,-4),receipt(1,-3)],
                     [receipt(0,-4),receipt(1,-4),receipt(1,-4)]]:
            failed=check(rows,bad)
            self.assertEqual([row['blocked'] for row in failed],['rejected']*2)
            self.assertEqual(len(assess(failed,-2,report)['open']),1)
        incomplete=check([receipt(0,-2,'pending'),receipt(1,-2,'missing')],bad)
        self.assertIn('Missing RTE_CLIENT_SECRET.',next(v.provider_checks(incomplete))['detail'])
        good=check([receipt(i,0) for i in range(2)],incomplete)
        final=assess(good,0,report)
        self.assertFalse(final['open'])
        self.assertEqual(len(final['recovered']),1)
        self.assertEqual(len(final['credentials']),2)
