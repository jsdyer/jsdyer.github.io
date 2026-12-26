"""Small clean captures and realistic mutations, including same-total swaps."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from reference_imports import CHECKS, CLAM, PORTS, review_issues
from import_checks import REGIONS

OLDER = '2026-01-03T08:00:00Z'
NOW = '2026-01-03T12:00:00Z'
HASH = 'b' * 64


class ReferenceChecks(unittest.TestCase):
    def verify(self, path, good, *bad):
        check = CHECKS[path][1]
        self.assertTrue(check(good), path)
        for i, changed in enumerate(bad):
            with self.subTest(path=path, change=i):
                try:
                    valid = check(changed)
                except (ValueError, TypeError, AttributeError, KeyError, IndexError):
                    valid = False
                self.assertFalse(valid)

    def test_api_history_same_day_files_and_version_counts(self):
        a = dict(capturedAt=NOW, apiCount=2, versionCount=3, file='data/captures/20260103T120000Z.json')
        b = dict(a, capturedAt=OLDER, file='data/captures/20260103T080000Z.json')
        doc = dict(captures=[a,b], latest=a['file'])
        self.verify('apiarchaeology/data/manifest.json', doc, dict(doc, latest=b['file']),
                    dict(doc, captures=[b,a], latest=b['file']), dict(doc, captures=[a,dict(b, versionCount=1)]))

    def test_dataset_archive_can_grow_but_a_previous_file_cannot_be_relabelled(self):
        def edition(stamp, n):
            key = stamp.replace('-','').replace(':','')
            return dict(id=key, captured_at=stamp, dataset_count=n, file=f'./data/snapshots/{key}/snapshot.json')
        a, b = edition(NOW, 9), edition(OLDER, 5)
        doc = dict(captured_at=NOW, dataset_count=9, captures=[a,b])
        self.verify('govdatagaps/data/manifest.json', doc, dict(doc, dataset_count=5),
                    dict(doc, captures=[a,dict(b, file=a['file'])]))

    def test_two_access_receipts_inside_one_second(self):
        a = dict(capturedAt='2026-02-01T00:00:05.222Z', path='captures/2026-02-01T00-00-05-222Z.json',
                 pages=5, checked=4)
        b = dict(a, capturedAt='2026-02-01T00:00:05.220Z', path='captures/2026-02-01T00-00-05-220Z.json')
        self.verify('accessreceipt/data/index.json', dict(captures=[a,b]),
                    dict(captures=[a,dict(b,path=a['path'])]), dict(captures=[dict(a,checked=6)]))

    def test_restroom_sources_can_change_scope_and_totals(self):
        a = dict(capturedAt=NOW, sourceUpdatedAt=OLDER, file='captures/20260103T120000Z.json',
                 scope='f'*16, count=10)
        b = dict(a, capturedAt=OLDER, file='captures/20260103T080000Z.json', scope='b'*16, count=5)
        doc = dict(capturedAt=NOW, sourceUpdatedAt=OLDER, count=10, captures=[a,b])
        self.verify('restroomreach/data/index.json', doc, dict(doc, count=5),
                    dict(doc, captures=[a,dict(b,sourceUpdatedAt=NOW)]))

    def test_hotspot_snapshot_matches_the_date_in_the_index(self):
        doc = dict(captured_at=NOW, checked_at=NOW, status='ready', errors=[], snapshot_count=2,
                   current='current.json', history='history.json', latest_snapshot='../archive/20260103T120000Z-abcdef123456.json')
        self.verify('hotspotledger/data/index.json', doc, dict(doc, captured_at=OLDER, checked_at=OLDER),
                    dict(doc, latest_snapshot='../archive/20260103T120000Z-abcdef.json'))

    def test_network_captures_have_different_histories_but_one_collection_time(self):
        a = dict(id='x', file='x.json', capturedAt=NOW, captures=3, stations=9)
        b = dict(a, id='y', file='y.json', captures=15)
        doc = dict(capturedAt=NOW, networks=[a,b])
        self.verify('dockdiary/data/index.json', doc, dict(doc, networks=[a,dict(b,file='x.json')]),
                    dict(doc, networks=[a,dict(b,capturedAt=OLDER)]))

    def test_funder_subset_respects_each_denominator(self):
        funder = dict(doi='10.13039/abc', workCount=8, worksWithAwardText=4)
        doc = dict(workCount=30, worksWithFunding=14, worksWithAwardText=8, exampleFunder=funder)
        self.verify('researchledger/data/funding-coverage.json', doc, dict(doc, worksWithAwardText=3),
                    dict(doc, exampleFunder=dict(funder, workCount=15)))

    def test_doi_and_landing_link_identify_same_article(self):
        a, b = '10.1234/paper-a', '10.1234/paper-b'
        row = dict(doi=a, status='listed', landing='https://doi.org/'+a)
        doc = dict(count=2, records={a:row, b:dict(doi=b,status='unlisted')})
        swapped = deepcopy(doc)
        swapped['records'][a]['landing'] = 'https://doi.org/'+b
        self.verify('researchledger/data/open-copies.json', doc, swapped, dict(doc, records={a:row,b:row}))

    def test_dataset_on_both_sides_of_comparison(self):
        item = dict(id='10.1234/one', year=2018, authors=['Lee'], creatorCount=4, related=[], relatedCount=0)
        a = dict(code='CA', page=1, total=12, items=[item])
        b = dict(a, code='GB')
        doc = dict(spec={'codes':['CA','GB'], 'from':2015, 'to':2020}, sides=[a,b])
        self.verify('researchledger/data/datasets.json', doc, dict(doc, sides=[b,a]),
                    dict(doc, sides=[a,dict(b,items=[item,item])]),
                    dict(doc, sides=[a,dict(b,items=[dict(item, year=2021)])]))

    def test_package_stats_have_dated_daily_totals_and_correct_package(self):
        package = dict(name='@org/test', source='https://registry.npmjs.org/@org%2Ftest', capturedAt=NOW,
                       versions=[dict(version='2-rc',publishedAt=NOW), dict(version='1',publishedAt=OLDER)],
                       tags={'latest':'1'})
        stats = {'from':'2026-01-01', 'through':'2026-01-02', 'period':'month', 'hits':50,
                 'points':[['2026-01-01',50],['2026-01-02',0]],
                 'source':'https://data.jsdelivr.com/v1/stats/packages/npm/@org/test?period=month'}
        doc = dict(packages=[dict(pkg=package, stats=stats, statsError='')], registries=[], capturedAt=NOW)
        broken = []
        for change in [dict(hits=51), dict(source=stats['source'].replace('test','other')),
                       dict(points=[['2026-01-01',0],['2026-01-01',50]])]:
            broken.append(dict(doc, packages=[dict(pkg=package, stats=dict(stats,**change), statsError='')]))
        self.verify('packagepulse/data/defaults.json', doc, *broken)
        def version(changes):
            return dict(doc,packages=[dict(pkg=package,stats=dict(stats,**changes),statsError='')])
        self.verify('packagepulse/data/defaults.json',version(dict(reportedHits=48,difference=-2)),
                    version(dict(reportedHits=48)),version(dict(difference=-2)),
                    version(dict(reportedHits=48,difference=2)), version(dict(reportedHits=51,difference=True)),
                    version(dict(hits=49,reportedHits=48,difference=-1)))
        doc['packages'][0].update(stats=None, statsError='unavailable')
        self.verify('packagepulse/data/defaults.json', doc)

    def test_newspaper_matches_the_topic_and_issue_link(self):
        row = dict(id='asset', date='1901-02-04', lccn='sn123', url='https://www.loc.gov/resource/sn123/1901-02-04/ed-1/')
        topic = dict(id='test', query='blue sea', operator='PHRASE', fromYear=1890, toYear=1910, total=20,
                     sourceUrl='https://www.loc.gov/?qs=blue+sea&ops=PHRASE&start_date=1890-01-01&end_date=1910-12-31',
                     records=[row], sourceSha256=HASH)
        self.verify('headlinevault/oldnews-oddities/data/shelf.json', dict(topics=[topic]), dict(topics=[dict(topic,query='fish')]),
                    dict(topics=[dict(topic,records=[dict(row,date='1901-02-05')])]))

    def test_canada_observance_can_move_earlier_and_federal_only_is_valid(self):
        places = [dict(id=r) for r in REGIONS]
        a = dict(id=1, date='2026-01-01', observedDate='2025-12-31', provinces=places, federal=1)
        b = dict(a, id=2, provinces=[])
        def edition(rows):
            return dict(years={'2026':rows})
        self.verify('holidayclock/data/canada.json', edition([a,b]), edition([a,dict(b,date='2025-12-31')]),
                    edition([a,dict(b,provinces=[places[0],places[0]])]), edition([a,a]))

    def test_uk_calendar_keeps_divisions_separate(self):
        days = [dict(date=f'2026-01-{n:02}') for n in range(1,10)] + [dict(date='2026-12-25')]
        divisions = dict.fromkeys(['england-and-wales','scotland','northern-ireland'],days)
        doc = dict(years=[2026], divisions=divisions)
        self.verify('holidayclock/data/uk.json', doc, dict(doc, years=[2026,2027]),
                    dict(doc, divisions=dict(divisions,scotland=days[:-1]+days[:1])))

    def test_menu_source_rollup_and_review_remain_separate(self):
        resource = dict(id='menu', status='needs_review', attempted_at=NOW, checked_at=NOW,
                        attempts=1,sha256=HASH,definition_sha256='a'*64)
        source = dict(id='cafe', status='needs_review', attempted_at=NOW, checked_at=NOW, reviewed_at='2025-12-31',
                      resources=[resource])
        doc = dict(attempted_at=NOW, checked_at=NOW, reviewed_at='2025-12-31', status='needs_review',
                   sources=[source],source_count=1)
        self.verify(CLAM, doc, dict(doc,status='ok'), dict(doc,sources=[dict(source,status='ok')]),
                    dict(doc,reviewed_at='2026-01-03'))
        self.assertEqual(review_issues(CLAM,doc),['Menu or hours sources awaiting review · 1'])
        resource.update(status='error', checked_at=OLDER, error='sensitive provider text')
        source.update(status='error', checked_at=OLDER)
        doc.update(status='error', checked_at=OLDER)
        self.verify(CLAM,doc)
        self.assertEqual(review_issues(CLAM,doc),['Menu or hours checks that failed · 1'])
        resource.update(error='SourceCheckError: Access wall; no retry: private text')
        self.assertEqual(review_issues(CLAM,doc)[-1],'Automated access blocked for 1 check across 1 restaurant')

    def test_old_port_schedules_still_count_but_do_not_advance_the_date(self):
        loaded = dict(code='A', season=2027, count=8, status='ok', checked_at=NOW, attempted_at=NOW)
        held = dict(loaded,code='B', season=2026, count=5, status='retained', checked_at=OLDER)
        absent = dict(code='C', season=None, count=0, status='pending', checked_at=None, attempted_at=NOW)
        doc = dict(checked_at=OLDER, attempted_at=NOW, sha256=HASH, state='partial', configured_port_count=3,
                   count=13, port_count=2, successful_count=1, failed_count=1, pending_count=1,
                   seasons=[2026,2027], ports=[loaded,held,absent])
        self.verify(PORTS,doc,dict(doc,count=8),dict(doc,checked_at=NOW),dict(doc,seasons=[2027]),
                    dict(doc,ports=[loaded,held,dict(absent,status='unavailable')]))
        self.assertEqual(review_issues(PORTS,doc),['Port schedules · 1 kept from earlier checks, 1 pending'])

        public = dict(doc, ports=[dict(held, code='SYD'), dict(absent,code='SJN'),
                                 dict(absent, code='HAL',status='unavailable')])
        self.assertEqual(review_issues(PORTS,public)[1:], ['Using the last verified schedule · Sydney',
                        'No verified schedule · Halifax', 'Awaiting publication · Saint John'])
        retained = dict(held, code='SJN', check_outcome='pending')
        denied = dict(absent, code='HAL', status='unavailable', check_outcome='policy')
        hybrid = dict(doc, ports=[loaded, retained, denied])
        self.verify(PORTS, hybrid, dict(hybrid, failed_count=2, pending_count=0),
                    dict(hybrid, ports=[dict(loaded, check_outcome='policy'), retained, denied]),
                    dict(hybrid, ports=[loaded, retained, dict(denied, check_outcome='pending')]))
        self.assertEqual(review_issues(PORTS,hybrid)[1:], ['Using the last verified schedule · Saint John',
                        'No verified schedule · Halifax', 'Awaiting publication · Saint John',
                        'Automated access could not be confirmed. No schedule was requested · Halifax'])

    def test_failed_checks_cannot_advance_last_success(self):
        doc = dict(checked=2,failed=1,watched=3,last_success=OLDER,last_attempt=NOW)
        self.verify('takedown-watcher/data/status.json',doc,dict(doc,checked=3),dict(doc,last_success=NOW))

    def test_hidden_parks_and_unlinked_advisories_do_not_imply_lost_data(self):
        doc = dict(count=2,source_park_count=3,advisory_count=5,source_advisory_count=6,linked_advisory_count=2,sha256=HASH)
        self.verify('parkready/data/status.json',doc,dict(doc,count=4),dict(doc,linked_advisory_count=6))

    def test_appliance_export_must_belong_to_the_claimed_view(self):
        doc = dict(source='https://example.org/d/abcd-1234',download='https://example.org/api/v3/views/abcd-1234/export.csv',
                   sha256=HASH,capturedAt=NOW,sourceUpdatedAt=OLDER,market='Canada')
        self.verify('tariffbench/data/appliances-status.json',doc,dict(doc,download=doc['download'].replace('1234','1235')),
                    dict(doc,source=doc['source'].replace('example','other')))

    def test_food_file_gap_or_duplicate_omission(self):
        files = dict.fromkeys(['index.json','foods-0.json','foods-1.json','foods-2.json'],HASH)
        missing = dict(food_code='1728',measure_code='1116',reason='Missing source label')
        doc = dict(source_sha256=HASH,files=files,source_url='https://example.org/catalog_2026.zip',
                   edition='2026',count=20,nutrient_records=50,omitted_portions=[missing])
        self.verify('recipemath/data/status.json',doc,dict(doc,edition='2027'),
                    dict(doc,omitted_portions=[missing,missing]),dict(doc,files={k:v for k,v in files.items()if k!='foods-1.json'}))


class CompanionChecks(unittest.TestCase):
    def verify(self, path, status, good, *bad):
        from reference_imports import COMPANIONS
        check = COMPANIONS[path][2]
        self.assertTrue(check(status,good),path)
        for i, changed in enumerate(bad):
            with self.subTest(path=path, change=i):
                try:
                    valid = check(status,changed)
                except (ValueError, TypeError, AttributeError, KeyError, IndexError):
                    valid = False
                self.assertFalse(valid)

    def test_annual_observations_can_gain_a_currency(self):
        status = dict(checked_at=NOW, latest_year=2018, observation_count=3)
        years = {'2017':dict(USD='1.12'), '2018':dict(USD='1.2',JPY='0.01299')}
        doc = dict(checked_at=NOW,years=years)
        self.verify('fxreceipt/annual-status.json',status,doc,dict(doc,checked_at=OLDER),
                    dict(doc,years={'2017':dict(EUR='1.5'),'2018':years['2018']}))

    def test_rfc_checksum_is_part_of_the_saved_file_identity(self):
        key = '20260103T080000Z-'+HASH[:10]
        first = dict(id=key, file='captures/'+key+'.json.gz', recordCount=10, bytes=880, sha256='a'*64,
                     capturedAt=OLDER, sourceSha256=HASH, through='2025-12')
        doc = dict(captures=[first], checkedAt=NOW, source='rfc')
        status = dict(checkedAt=NOW,capturedAt=OLDER,records=10,sourceSha256=HASH,
                      through='2025-12',retainedCaptures=1, source='rfc')
        self.verify('rfctrail/data/status.json',status,doc,
                    dict(doc,captures=[dict(first,id=key+'0')]),dict(doc,captures=[dict(first,bytes=True)]))

    def test_fireball_previous_count_and_net_change(self):
        old = dict(capturedAt=OLDER, count=5, located=2, earliest='2000-01-01 01:02:03',
                   latest='2026-01-01 01:02:03',file='captures/20260103T080000Z.json',comparison=None)
        current = dict(old, capturedAt=NOW,count=6,file='captures/20260103T120000Z.json',
                       comparison=dict(added=2,absent=1,changed=1))
        status = dict(retrieved_at=NOW,records=6,located=2,captures=2,through=old['latest'])
        doc = dict(captures=[current,old])
        self.verify('fireballledger/data/status.json',status,doc,dict(captures=[current,dict(old,count=6)]),
                    dict(captures=[current,dict(old,located=6)]))
        self.verify('fireballledger/data/status.json',status,dict(captures=[dict(current,comparison=None),dict(old,count=2)]))

    def test_book_title_prefix_and_author_protect_checkout_identity(self):
        group = dict(title='Life of Pi (audio)',author='Yann Martel',format='AUDIOBOOK',channel='Digital',
                     months={'2025-02':3,'2025-05':0})
        book = dict(id='pi',title='Life of Pi',surname='Martel',query='https://example.org/?%24q=%22Life+of+Pi%22',groups=[group])
        status = dict(checked_at=NOW,records=1)
        def capture(groups):
            return dict(checked_at=NOW,books=[dict(book,groups=groups)])
        self.verify('bookgraveyard/sources/borrow-waves-status.json',status,capture([group]),
                    capture([dict(group,author='Other')]),capture([dict(group,title='Life of Pigs')]),capture([group,group]))

    def test_transit_shapes_are_counted_by_route(self):
        status = dict(retrieved='2026-01-02',feedStart='2025-11-01',feedEnd='2026-01-31',
                      routes=2,lines=1,feedVersion='edition')
        points = [[49.1,-123.2],[49.3,-123.1]]
        a,b = dict(id='a',shapes={'0':points,'1':points[::-1]}),dict(id='b')
        doc = dict(status,routes=[a,b])
        self.verify('translink/data/network-status.json',status,doc,dict(doc,routes=[a,dict(id='a')]),
                    dict(doc,feedVersion='other'),dict(doc,routes=[dict(a,shapes={'0':[p[::-1] for p in points]}),b]))

    def test_network_checksum_and_embedded_asn_must_both_match(self):
        import json, hashlib
        path = 'backbonecompare/data/status.json'
        network = dict(asn=10,ripe=dict(status='ok',data=dict(resource='10')))
        good = dict(checked_at=NOW,networks={'10':network})
        def receipt(doc):
            encoded=(json.dumps(doc,ensure_ascii=False,indent=2)+'\n').encode()
            return dict(checked_at=NOW,count=1,sha256=hashlib.sha256(encoded).hexdigest())
        bad = dict(good,networks={'11':network})
        self.verify(path,receipt(good),good,dict(good,extra=True),bad)
        from reference_imports import COMPANIONS
        self.assertFalse(COMPANIONS[path][2](receipt(bad),bad))
