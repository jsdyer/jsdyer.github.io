"""Damage a date, key or total while leaving the overall count unchanged."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from import_checks import check_import
from integrity_monitor import capture_history, run, CATALOGUE_URL
import index_checks
import paired_imports as pair

T = '2026-12-14T18:00:00Z'
OLD = '2026-12-13T17:00:00Z'
DAY = '2026-12-14'
ROOT = 'https://coolcode.ca/'


class Records(unittest.TestCase):
    def check(self, path, doc, **damage):
        url,slug = ROOT+path,path.split('/')[0]
        self.assertEqual(check_import(slug,url,doc),[],path)
        self.assertTrue(check_import(slug,url,dict(doc,**damage)),path)

    def test_hourly_forecasts_reconcile_the_actual_window(self):
        from import_checks import instant
        start = int(instant(T).timestamp())
        trip = dict(route='40', stop='Central', towards='East', forecast=start+3600, scheduled=start+3590)
        for city in ('portland', 'helsinki'):
            path = 'transitreceipt/data/world/'+city+'.json'
            source = dict(status='ok', checkedAt=T, lastSuccessAt=T)
            sample = dict(total=1, rows=[trip], checkedAt=T, issuedAt=T)
            doc = dict(city=city, checkedAt=T, sources={city: source}, issue=None, sample=sample)
            for change in (dict(total=2), dict(total=True), dict(total=0, rows=[]), dict(issuedAt=OLD),
                           dict(rows=[dict(trip, forecast=start+3601)]), dict(rows=[dict(trip, stop='')])):
                self.check(path, doc, sample=dict(sample, **change))
            self.check(path, dict(doc, sample=dict(sample, rows=[trip]*100, total=101)), city='wrong')

    def test_swedish_daily_forecast_samples_reconcile_both_feeds(self):
        from import_checks import instant
        start = int(instant(T).timestamp())
        trip = dict(route='40', stop='Central', towards='East', forecast=start, scheduled=start+10)
        ok = dict(status='ok', checkedAt=T, lastSuccessAt=T)
        doc = dict(checkedAt=T, sources=dict(static=ok, realtime=ok), issue=None)
        ul = dict(operator='ul', matched=1, updates=2, cancelled=1, checkedAt=T, issuedAt=T,
                  rows=[dict(trip, delay=-10)])
        sl = dict(total=691, rows=[trip]*100, issuedAt=T, checkedAt=T)
        for city, sample in [('sweden', ul), ('stockholm', sl)]:
            path = 'transitreceipt/data/world/'+city+'.json'
            valid = dict(doc, sample=sample)
            if city == 'stockholm':
                valid['city'] = city
            self.check(path, valid, sources={'static': ok})
            self.check(path, valid, sources=dict(static=ok, realtime=dict(ok, lastSuccessAt=OLD)))
            self.check(path, valid, issue='unmatched')
            for change in (dict(rows=sample['rows'][:-1]), dict(issuedAt=OLD),
                           dict(rows=[dict(trip, forecast=start+3601, delay=3591)] * len(sample['rows']))):
                self.check(path, valid, sample=dict(sample, **change))
        for change in (dict(matched=True), dict(cancelled=2), dict(operator='sl'), dict(rows=[dict(trip, delay=10)])):
            self.check('transitreceipt/data/world/sweden.json', dict(doc, sample=ul), sample=dict(ul, **change))
        self.check('transitreceipt/data/world/stockholm.json', dict(doc, city='stockholm', sample=sl),
                   sample=dict(sl, total=99))

    def test_quiet_and_failed_checks_may_only_retain_older_forecasts(self):
        from import_checks import instant
        start = int(instant(OLD).timestamp())
        trip = dict(route='40', stop='Central', towards='East', forecast=start, scheduled=start)
        sample = dict(total=1, rows=[trip], checkedAt=OLD, issuedAt=OLD)
        for state, issue, last in [('ok', 'quiet', T), ('ok', 'unmatched', T), ('rejected', None, OLD)]:
            receipt = dict(status=state, checkedAt=T, lastSuccessAt=last)
            doc = dict(city='portland', checkedAt=T, sources={'portland': receipt}, issue=issue, sample=sample)
            current = int(instant(T).timestamp())
            relabelled = dict(total=1, checkedAt=T, issuedAt=T,
                              rows=[dict(trip, forecast=current, scheduled=current)])
            self.check('transitreceipt/data/world/portland.json', doc, sample=relabelled)

    def test_transit_checks(self):
        self.check('transitreceipt/data/schedule-status.json',dict(translink=T,halifax=OLD,oldest=OLD),oldest=T)
        sources={k:dict(checked=OLD,count=22) for k in ('nyc','london','stm','sto','directory','operators','england')}
        sources['directory']['checked']=T
        self.check('transitreceipt/data/world/status.json',dict(sources=sources,checked=OLD),checked=T)
        sample=dict(vehicle_reports=17,with_stop=3,monitored_stop=2,identifiable_fresh=1,encounters=0)
        d=dict(last_capture=OLD,archive_count=5,collection=dict(checked_at=T,providers=[
            dict(name='Halifax',status='collected',sample=sample)]))
        bad=deepcopy(d['collection'])
        bad['providers'][0]['sample']['encounters']=2
        self.check('transitreceipt/data/status.json',d,collection=bad)
        d=dict(start=DAY,through='2026-12-31',edition='fall',retrieved=T,sha256='a'*64,
               source='https://gtfs.halifax.ca/static/google_transit.zip',routes=2,trips=4,stops=5,stop_times=8)
        self.check('meetbytime/status.json',d,stop_times=7)
        self.check('meetbytime/status.json',d,retrieved='2026-12-14T01:30:00Z')

    def test_financial_year_keys(self):
        d=dict(years=['2024-2025','2025-2026'],sha256=dict(service='a'*64,standards='b'*64),
               organizations=1,services=2,service_years=3,standards=1)
        self.check('servicepromise/status.json',d,years=['2024-2025','2024-2025'])
        self.check('servicepromise/status.json',d,service_years=5)
        tables=['11100222','11100233','11100223','11100224','11100225','11100192']
        inventory=[dict(table=k,latest_reference_year='2024') for k in tables]
        self.check('budgetmirror/data/status.json',dict(sources=inventory,profile_count=10,checked_at=T),
                   sources=inventory[1:]+inventory[-1:])

    def test_months_and_hours(self):
        doc=dict(month='2024-02',stations=5,examples={'CAN01104570':dict(days={'29':[0,-2,None]})})
        self.check('weatherarchive/climate/month.json',doc,month='2025-02')
        self.check('weatherarchive/climate/layers.json',dict(months=['2026-01','2025-12']),months=['2026-01','2025-11'])
        self.check('weatherarchive/uk/data/status.json',dict(checked=T,dates=[DAY],last=DAY+'T15',count=137,
                   fields=['temperature','mslp','humidity','wind_speed']),last=OLD[:13])
        days=[f'2026-12-{n:02}' for n in range(1,15)]
        self.check('weatherarchive/uk/data/status.json',dict(checked=T,dates=days,last=DAY+'T15',count=137,
                   fields=['temperature','mslp','humidity','wind_speed']),count=246)
        runs={'test':[T]}
        f=dict(run=DAY+' 18:00',valid='2026-12-15 00:00',hours=6,sha256='a'*64,
               file='map-2026121418-cloud-06.png',product='cloud')
        images=dict(runs=runs,checked=T,frames=[f])
        self.check('weatherarchive/uk/data/models.json',dict(MODELS=dict(runs=runs,checked=T), MAP_IMAGES=images),
                   MAP_IMAGES=dict(images,frames=[dict(f,valid=DAY+' 00:00')]))

    def test_weather_seams_and_source_seasons(self):
        root='https://api.weather.gc.ca/x?CLIMATE_IDENTIFIER=123&datetime='
        a,b=root+'2026-01-01/2026-06-30',root+'2026-07-01/2026-12-31'
        d=dict(first='2026-02-10',last=DAY,count=7,reports=100,weather=[a,b],sha256='a'*64,
               file='calendar-'+'c'*16+'.json.gz')
        self.check('rinkweather/data/status.json',d,weather=[a,b.replace('07-01','07-02')])
        base='https://www.inf.gov.nt.ca/'
        self.check('winterroadcalendar/data/reference-status.json',
                   dict(index=base,pdf=base+'2026.pdf',latest_winter='2025–26',updated=DAY,checked_at=DAY),
                   latest_winter='2024–25')

    def test_winter_workbook_edition_and_archive(self):
        base = 'https://gnwt.ca/'
        reference = dict(index=base+'resources/winter-roads', workbook=base+'documents/roads%202026.xlsx',
                         issued='2026-12-16', first=1993, last=2025, latest_winter='2025–26',
                         archive='infrastructure-2026-12-16.json', checked_at='2026-12-25', sha256='a'*64)
        for change in (dict(last=2024), dict(first=2026), dict(latest_winter='2025–27'),
                       dict(index='https://example.org/'), dict(workbook=base+'2026.pdf'),
                       dict(workbook=base+'2025.xlsx'), dict(workbook='https://example.org/2026.xlsx'),
                       dict(issued='2026-12-17'), dict(checked_at='2026-12-15'),
                       dict(archive='../infrastructure-2026-12-16.json'), dict(sha256='a'*63)):
            with self.subTest(change=change):
                self.check('winterroadcalendar/data/reference-status.json', reference, **change)

    def test_snapshots_verify_more_than_filename_prefix(self):
        row=dict(capturedAt=T,sourceUpdatedAt=OLD,sourceSha256='b'*64,sourceRecordCount=9,
                 coverage=dict(owners=[],objectTypes=[]),recordCount=9,bytes=500,
                 file='captures/20261214T180000Z-bbbbbbbbbb.json.gz')
        doc=dict(schema='coolcode.orbitalcensus.v1',checkedAt=T,captures=[row])
        self.check('orbitalcensus/data/index.json',doc,captures=[dict(row,recordCount=8)])
        prior=capture_history(doc,[],[],'orbitalcensus')
        issues=[]
        row['sourceSha256']='b'*63+'f'
        capture_history(doc,prior,issues,'orbitalcensus')
        self.assertTrue(issues)
        self.assertTrue(check_import('chargegaps',ROOT+'chargegaps/data/index.json',doc))
        # A schema string in an unrelated feed must not switch its identity fields.
        external = dict(schema='coolcode.chargegaps.index.v1',captures=[dict(capturedAt=T,file='example.json')])
        self.assertEqual(len(capture_history(external,[],[],'statusledger')),1)
        station=dict(capturedAt=T,sourceUpdatedAt=OLD,sourceCommit='c'*40,count=5,sha256='a'*64,
                     coverage=['CA'],expandedBytes=500,file='captures/20261214T180000Z-cccccccc.json.gz')
        self.check('chargegaps/data/index.json',dict(schema='coolcode.chargegaps.index.v1',checkedAt=T,captures=[station]),
                   captures=[dict(station,sourceCommit='f'*40)])

    def test_broadcasting_cannot_silently_leave_a_band_empty(self):
        from data_integrity import SPECTRUM_KINDS, ATLAS, AUTHORIZATIONS
        from integrity_monitor import spectrum_disagreement
        from import_checks import REGIONS
        report = dict(sourceRows=3, mappedRows=3, withTx=3, receiveOnly=0, withoutFrequency=0,
                      recoveredRows=0, regions={**dict.fromkeys(REGIONS, 0), 'NS': 3},
                      excludedByReason={}, csvSha256='b'*64, extractDate=DAY)
        sources = {kind: dict(report=report, bands=[{'NS': [1, 1]} for _ in range(3)])
                   for kind in SPECTRUM_KINDS - {'terrestrial'}}
        d = dict(sources=sources, edges=[[0, 535], [535, 1605], [1605, 108000]])
        self.assertTrue(index_checks.authorizations({'count':3}, d))
        for i in (1, 2):
            bad = deepcopy(d)
            bands = bad['sources']['broadcast']['bands']
            bands[i] = {}
            bands[0]['NS'][0] += 1
            self.assertFalse(index_checks.authorizations({'count':3}, bad))
        documents = {AUTHORIZATIONS:d, ATLAS:dict(imports={k:dict(report) for k in sources})}
        self.assertFalse(spectrum_disagreement(documents))
        maritime = documents[ATLAS]['imports']['maritime']
        maritime['csvSha256'] = 'a' * 64
        self.assertTrue(spectrum_disagreement(documents))
        maritime['extractDate'] = OLD[:10]
        self.assertFalse(spectrum_disagreement(documents))

    def test_recalls(self):
        self.check('recallradar/data-status.json',dict(retrievedAt=T,built=DAY,transportUpdated=DAY,matched=5,records=12),
                   matched=13)
        path = 'recallradar/us/data/status.json'
        rows = dict(exported=4, added=0, latestAdded=None)
        doc = dict(checked=T, exports=dict(Recall=DAY, Warning=OLD[:10]), latest=DAY, notices=8,
                   sources=dict(Recall=rows, Warning=rows))
        self.check(path, doc, latest=OLD[:10])
        doc['exports']['Recall'] = OLD[:10]
        doc['sources']['Warning'] = dict(rows, added=2, latestAdded=DAY)
        doc['notices'] = 10
        for damage in [dict(notices=8), dict(latest=OLD[:10]), dict(checked=OLD),
                       dict(sources=dict(Recall=rows, Warning=dict(rows, added=2))),
                       dict(sources=dict(Recall=rows, Warning=dict(rows, added=2, latestAdded=OLD[:10])))]:
            self.check(path, doc, **damage)
        r=dict(start='2026-01',end='2026-02',models=['A','B'],seat='Example',subject='Label',published=DAY)
        self.check('recallradar/car-seats/notices.json',dict(records=[r,r],notices=2,models=2),models=4)

    def test_water_and_unreadable_dates(self):
        r=dict(id='isc-10',community_id='1',system='test',status='Lifted',issued='2023-01-01',
               long_term='2024-01-01',lifted='2025-01-01')
        self.check('waternotice/data/isc.json',dict(edition=DAY,records=[r]),records=[dict(r,status='Active')])
        regions=[dict(region=str(i),url='https://example.org/?tag='+str(i),edition=DAY,places={}) for i in range(1,18)]
        self.check('waternotice/data/quebec.json',dict(checked=DAY,regions=regions),
                   regions=regions[1:]+[dict(regions[0],url=regions[1]['url'])])
        e=dict(operating='Example',legal='',decision='2/29/2019',day=None)
        self.check('lmiatrail/data/compliance.json',dict(count=1,rows=[e]),rows=[dict(e,day='2019-03-01')])


class Companions(unittest.TestCase):
    def test_year_file_and_historical_identity(self):
        files={'2025':'years/2025-'+'a'*16+'.json'}
        d=dict(first=2025,editions=1,files=files,dated=3,targets=4,count=10)
        row=dict(observed=T,source_sha256='b'*64,files=files)
        self.assertTrue(pair.register(d,[row]))
        self.assertFalse(pair.register(d,[dict(row,files={'2025':'years/2024-'+'a'*16+'.json'})]))
        self.assertNotEqual(index_checks.history('crtcfile',True,[row]),
                            index_checks.history('crtcfile',True,[dict(row,source_sha256='c'*64)]))

    def test_missing_season_and_conflicting_duration_are_preserved(self):
        years={'2022':[None,None,None,'missing'],'2023':['2023-12-01','2023-12-10',7,'duration-differs']}
        x=dict(source=dict(issued=DAY,sha256='a'*64,marker_notes={}),routes={'r':dict(name='test',seasons=years)})
        d=dict(routes=1,issued=DAY,dated_records=1,route_seasons=2)
        self.assertTrue(pair.winters(d,x))
        years['2023'][3]='recorded'
        self.assertFalse(pair.winters(d,x))

    def test_current_outages_exclude_historical_rows(self):
        now='20261214130000'
        def event(v):return dict(id=v+'ab',customers=0,history=[[v,'']],last=v)
        doc=dict(version=now,events=[event('20261213090000'),event(now)])
        self.assertTrue(pair.outages(dict(edition=now,records=1),doc))
        self.assertFalse(pair.outages(dict(edition=now,records=2),doc))

    def test_multiple_prizes_and_month_only_archives(self):
        award=dict(id='10',year=1990,field='X',name='Test')
        status=dict(count=1,records=2,first=1990,last=1991)
        self.assertTrue(pair.prizes(status,[award,dict(award,year=1991)]))
        self.assertFalse(pair.prizes(status,[award,award]))
        key=sha256(b'Test|2024-03|101').hexdigest()[:14]
        row=dict(start='',end='2024-03',parties='Test',industry='101',source=1,id=key+'-1')
        other=dict(start=DAY,end='',parties='Current',industry='105',source=0,
                   id=sha256(b'Current|2026-12-14|105').hexdigest()[:14]+'-1')
        self.assertTrue(pair.mergers(dict(records=2),[row,other]))
        self.assertFalse(pair.mergers(dict(records=2),[dict(row,parties='Wrong'),other]))

    def test_public_name_is_not_an_id(self):
        rows=[dict(group=k,name='Same',trade='',industry='Company') for k in
              ['Banks','Loan Companies','Trust Companies','Foreign Bank Representative Offices']]
        status=dict(count=4,sha256='a'*64,updated=DAY,checked_at=T)
        self.assertTrue(pair.banks(status,rows))
        self.assertFalse(pair.banks(status,rows[1:]+rows[-1:]))
        premises=[['Test','Food Shop','Active','','']]*4
        self.assertTrue(pair.permits(status,premises))
        self.assertFalse(pair.permits(status,premises[:-1]))
        fields='street city postal installation start end days reason elevators floors installed interval major control'.split()
        rec=['x','city','postal','id',T,OLD,2,'repair',2,25,1986,'','','']
        status.update(source='source')
        self.assertTrue(pair.elevators(status,dict(status,fields=fields,rows=[rec]*4)))
        self.assertFalse(pair.elevators(status,dict(status,fields=fields[::-1],rows=[rec]*4)))

    def test_companion_failure_retains_the_last_clean_baseline(self):
        root=ROOT+'petitionpulse/data/'
        probe=dict(url=root+'status.json',label='Petition records',value=OLD[:10],count=1,
                   path=['checked_at'],count_at={'path':['records'],'unit':'petitions'})
        tool=dict(id='petitionpulse',access='browser',source='x',title='Petitions',url='/petitionpulse/',
                  data_info=dict(mode='snapshot',probes=[probe]))
        doc=dict(id='e-1234',opened='2026-10-01',deadline='2026-12-16',checked=T,
                 history=[[DAY,10],[DAY,9]],total=9,regions={'Ontario':6})
        files={CATALOGUE_URL:[tool],root+'status.json':dict(checked_at=T,records=1),
               root+'index.json':dict(items=[doc])}
        def read(url):
            if url not in files:raise TimeoutError
            return deepcopy(files[url])
        def scan(old=None):return run([tool],T,old,fetch=read)
        def field(d):return d['tools'][0]['checks'][0]
        original=scan()
        self.assertNotIn('issues',field(original))
        doc['total']=10
        bad=scan(original)
        self.assertIn('issues',field(bad))
        del files[root+'index.json']
        failed=scan(bad)
        self.assertEqual(field(failed)['baseline'],field(original)['baseline'])
        self.assertEqual(field(failed)['runs'],2)
        doc['total']=9
        files[root+'index.json']=dict(items=[doc])
        self.assertEqual(len(scan(failed)['recovered']),1)
