import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from integrity_monitor import run, CATALOGUE_URL, SECTION_PROBES, check_catalogue, identity
from refresh_dates import check_url
from static_checks import SUPPORTED
from import_checks import CHECKS

AT = '2026-12-15T21:00:00Z'
LATER = '2026-12-15T22:00:00Z'
URL = 'https://coolcode.ca/sample/index.json'


def sample():
    return dict(id='sample', title='Sample', access='browser', url='/sample/',
                source='https://github.com/jsdyer/sample',
                data_info=dict(mode='snapshot', probes=[
                    dict(url=URL, path=['date'], label='Facilities', value='2026-12-15',
                         count_at=dict(path=['n'], unit='sites'), count=100),
                    dict(url=URL, path=['checked'], label='Checked', value='2026-12-15')]))


class Hourly(unittest.TestCase):
    def setUp(self):
        self.tools = [sample()]
        self.doc = dict(date='2026-12-15', checked='2026-12-15', n=100)
        self.calls = []

    def read(self, url):
        self.calls.append(url)
        if url == CATALOGUE_URL:
            return self.tools
        self.assertEqual(url, URL)
        return self.doc

    def scan(self, prior=None, **kw):
        return run(self.tools, LATER if prior else AT, prior, self.read, **kw)

    def test_power_return_rechecks_only_split_publications_and_revalidates_both_files(self):
        status = 'https://coolcode.ca/powerreturn/data/status.json'
        index = 'https://coolcode.ca/powerreturn/data/index.json'
        old, new = '20261215190000', '20261215200000'
        tool = dict(id='powerreturn', title='Power Return', access='browser', url='/powerreturn/',
                    source='https://github.com/jsdyer/powerreturn', data_info=dict(mode='mixed', probes=[
                        dict(url=status, path=['checked_at'], label='Source check', precision='minute',
                             value='2026-12-15 20:00 UTC', count=1, count_at=dict(path=['records'],unit='outages'))]))
        def page(version):
            return dict(version=version, events=[dict(id='0123456789abcdef', last=version,
                        customers=10, history=[[version, None]])])
        def observe(updated, after, first=new, budget=360):
            calls = []
            def fetch(url):
                calls.append(url)
                if url == status:
                    if updated is None:
                        raise TimeoutError
                    return updated
                self.assertEqual(url,index)
                return page(after)
            shared = {CATALOGUE_URL:[tool], status:dict(edition=old, records=0, checked_at=AT), index:page(first)}
            result = run([tool], LATER, fetch=fetch, shared=shared, budget=budget)
            self.assertEqual(shared[status]['edition'],old)
            return result['tools'][0]['checks'][0], calls
        good = dict(edition=new, records=1, checked_at=LATER)
        reading, calls = observe(good,new)
        self.assertEqual(calls,[status,index])
        self.assertNotIn('issues',reading)
        self.assertIn('second read',reading['notice'])
        self.assertEqual(reading['baseline'],['2026-12-15 22:00 UTC',1])
        for data, edition in [(None,new),(good,old),(dict(good,records=2),new),
                              (dict(good,edition=old),old),(dict(good,checked_at='2026-12-15T19:59:00Z'),new)]:
            failed, calls = observe(data,edition)
            self.assertIn('issues',failed)
            self.assertLessEqual(len(calls),2)
            self.assertEqual(failed['baseline'],['2026-12-15 20:00 UTC',1])
        for options in [dict(first=old),dict(budget=0),dict(first='invalid')]:
            failed, calls = observe(good,new,**options)
            self.assertIn('issues',failed)
            self.assertEqual(calls,[])

    def test_retained_source_needs_review_only_when_designated(self):
        probes = self.tools[0]['data_info']['probes']
        for i, p in enumerate(probes):
            p['notice_if'] = dict(path=['kept'], equals=True, text='Saved copy', review=i == 0)
        good = self.scan()
        self.doc.update(kept=True, n=104)
        bad = self.scan(good)
        checked, normal = bad['tools'][0]['checks']
        self.assertEqual(checked['issues'], ['Saved copy'])
        self.assertEqual(checked['baseline'][1], 100)
        self.assertEqual(normal['notice'], 'Saved copy')
        self.assertNotIn('issues', normal)
        self.doc.update(kept=False)
        good = self.scan(bad)['tools'][0]['checks'][0]
        self.assertNotIn('issues', good)
        self.assertEqual(good['baseline'][1], 104)

    def test_current_reads_only_and_no_catalogue_edits(self):
        self.doc['n'] = 110
        report = self.scan()
        self.assertEqual(self.calls, [CATALOGUE_URL, URL])
        self.assertEqual(self.tools, [sample()])
        self.assertEqual(report['tools'][0]['checks'][0]['baseline'][-1], 110)
        self.calls.clear()
        self.scan(report, shared={URL: self.doc})
        self.assertEqual(self.calls, [CATALOGUE_URL])

    def test_holds_baseline_through_partial_reads_then_recovers(self):
        self.doc['n'] = 80
        report = self.scan()
        self.assertIn('20%', report['tools'][0]['checks'][0]['issues'][0])
        self.doc['n'] = 'SECRET ERROR'
        self.tools[0]['data_info']['probes'][0]['count'] = 80
        self.tools[0]['data_info']['probes'].reverse()
        report = self.scan(report)
        self.assertNotIn('SECRET ERROR', json.dumps(report))
        self.assertIsNone(report['tools'][0]['checks'][1]['observed'])
        self.doc['n'] = 77
        report = self.scan(report)
        reading = report['tools'][0]['checks'][1]
        self.assertEqual(reading['runs'], 3)
        self.assertEqual(reading['since'], AT)
        self.assertEqual(reading['baseline'][1], 100)
        self.doc['n'] = 101
        recovered = self.scan(report)
        self.assertEqual(recovered['recovered'][0]['at'], LATER)
        self.assertNotIn('issues', recovered['tools'][0]['checks'][1])
        self.assertEqual(self.scan(recovered)['recovered'], recovered['recovered'])

    def test_time_budget_never_gives_false_pass_or_leaks_errors(self):
        report = self.scan(budget=0)
        self.assertTrue(report['directory_warning'])
        self.assertTrue(all(c['issues'] and c['observed'] is None for c in report['tools'][0]['checks']))
        self.assertEqual(self.calls, [])

    def test_changed_measurement_is_not_a_recovery(self):
        self.doc.update(n=0, checked='2026-12-14')
        before = self.scan()
        checks = before['tools'][0]['checks']
        self.assertIn('zero', checks[0]['issues'][0])
        self.assertIn('backwards', checks[1]['issues'][0])
        p = self.tools[0]['data_info']['probes'][0]
        p.update(count=2, integrity_revision=2)
        self.doc['n'] = 2
        after = self.scan(before)
        self.assertNotIn('issues', after['tools'][0]['checks'][0])
        self.assertFalse(after['recovered'])
        self.assertEqual(after['changed_definitions'][0]['label'], 'Facilities')

    def test_equal_size_directory_shuffling_is_safe_but_wrong_ids_are_not(self):
        a, b = sample(), dict(sample(), id='second', url='/second/')
        self.assertEqual(check_catalogue([a,b], [b,a]), ({},''))
        self.assertEqual(len(check_catalogue([a,b], [a,a])[0]), 2)
        problems, warning = check_catalogue([a,b], [dict(a,url=b['url']),b])
        self.assertIn('destination',problems['sample'])
        self.assertFalse(warning)
        self.assertTrue(check_catalogue([a], [a,b])[1])

    def test_maple_label_keeps_the_starter_label_baseline(self):
        from import_checks import import_rule
        old = dict(url='https://coolcode.ca/labelcompare/data/examples.json',
                   path=['capturedAt'], precision='minute',
                   count_at=dict(path=['records'], measure='length', unit='label examples'))
        current = dict(old, url='https://coolcode.ca/maplelabel/labelcompare/data/examples.json')
        self.assertEqual(identity('labelcompare', old), identity('maplelabel', current))
        self.assertIsNotNone(import_rule('maplelabel', current['url']))
        self.assertNotEqual(identity('maplelabel', current), identity('maplelabel', dict(current, count_at={})))

    def test_relocated_files_keep_previous_readings_and_check_the_new_url(self):
        for host, section, name, field in (
                ('parkvisits', 'parkencounters', 'series.json', 'checked'),
                ('atlanticdial', 'dialback', 'radio.json', 'captured')):
            with self.subTest(section=section):
                previous = f'https://coolcode.ca/{section}/{name}'
                current = f'https://coolcode.ca/{host}/{section}/{name}'
                probe = dict(url=previous, label='Source checked', value='2026-12-15', path=[field])
                old = dict(sample(), id=section, url=f'/{section}/', data_info=dict(mode='snapshot', probes=[probe]))
                before = run([old], AT, fetch={CATALOGUE_URL: [old], previous: {field: '2026-12-15'}}.__getitem__)
                moved = dict(probe, url=current, value='2026-12-12', label='Archive check')
                new = dict(sample(), id=host, url=f'/{host}/', data_info=dict(mode='mixed', probes=[moved]))
                after = run([new], LATER, before, fetch={CATALOGUE_URL: [new], current: {field: '2026-12-12'}}.__getitem__)
                check, = after['tools'][0]['checks']
                self.assertEqual(check['url'], current)
                self.assertEqual(check['baseline'], ['2026-12-15', None])
                self.assertIn('reported date moved backwards', check['issues'])
                self.assertFalse(after['changed_definitions'])
                self.assertNotEqual(check['key'], identity(host, dict(moved, integrity_revision=2)))
                self.assertNotEqual(check['key'], identity(host, dict(moved, path=['revised'])))

    def test_directory_guide_remains_monitored_without_a_catalogue_listing(self):
        root = Path(__file__).resolve().parents[1]
        doc = json.loads((root / 'merged/doctorcompass/web/config.json').read_text())
        url = 'https://coolcode.ca/directory/doctorcompass/config.json'
        calls = []
        def fetch(address):
            calls.append(address)
            return {CATALOGUE_URL: [], url: doc}[address]

        report = run([], AT, fetch=fetch, sections=SECTION_PROBES)
        self.assertEqual(calls, [CATALOGUE_URL, url])
        self.assertFalse(report['directory_warning'])
        self.assertEqual(report['expected_checks'], 1)
        row, = report['tools']
        self.assertEqual((row['id'], row['section']), ('doctorcompass', 'directory'))
        self.assertNotIn('directory', row)
        self.assertTrue(row['reconciled'])
        check, = row['checks']
        self.assertEqual(check['observed'], [doc['reviewed'], 13])
        self.assertEqual(check['unit'], 'regions')
        self.assertNotIn('issues', check)
        legacy = dict(SECTION_PROBES[0]['data_info']['probes'][0],
                      url='https://coolcode.ca/doctorcompass/config.json')
        self.assertEqual(check['key'], identity('doctorcompass', legacy))

        # A complete-looking count can hide a lost jurisdiction. Neither that
        # mistake nor an older date can replace the accepted report baseline.
        doc['regions'][0] = doc['regions'][1]
        doc['reviewed'] = '2001-01-01'
        result = run([], LATER, report, fetch, sections=SECTION_PROBES)
        reading = result['tools'][0]['checks'][0]
        self.assertEqual(reading['baseline'], check['observed'])
        self.assertIn('reported date moved backwards', reading['issues'])
        self.assertTrue(any('13 jurisdictions' in issue for issue in reading['issues']))
        self.assertFalse(result['changed_definitions'])

    def test_real_catalogue_checks_point_to_published_files(self):
        tools=json.loads((Path(__file__).resolve().parents[1]/'data/tools.json').read_text())
        self.assertFalse({t['id'] for t in tools} & {s['id'] for s in SECTION_PROBES})
        tools.extend(SECTION_PROBES)
        paths={p['url'].removeprefix('https://coolcode.ca/') for tool in tools
               for p in tool['data_info'].get('probes', [])}
        self.assertFalse(CHECKS.keys()-paths)
        self.assertFalse(SUPPORTED-{tool['id'] for tool in tools})
        for tool in tools:
            for p in tool['data_info'].get('probes', []):
                check_url(p['url'])


class DrawerChecks(unittest.TestCase):
    def setUp(self):
        self.tool = sample()
        self.tool['id'] = 'datadrawer'
        self.url = 'https://coolcode.ca/datadrawer/data/status.json'
        self.tool['data_info']['probes'] = [dict(
            url=self.url, path=['attempted'], precision='minute', label='Latest collection attempt',
            count_at=dict(path=['drawers'], measure='length', unit='collections'), count=2,
            value='2026-12-15 20:00 UTC')]
        self.rows = {k: dict(id=k, attempted=AT, checked=AT, errors=[], first='2000-01',
                             last='2003-01', periods=4, rows=12) for k in ('rent', 'jobs')}
        self.doc = dict(drawers=self.rows, attempted=AT, checked_at=AT, errors=[])
        self.good = self.scan()
        self.assertNotIn('issues', self.reading(self.good))

    def scan(self, prior=None):
        def read(url):
            if url == CATALOGUE_URL:
                return [self.tool]
            self.assertEqual(url, self.url)
            if not self.doc:
                raise OSError
            return self.doc
        return run([self.tool], LATER if prior else AT, prior, read)

    def reading(self, report):
        return report['tools'][0]['checks'][0]

    def test_substitution_outage_and_recovery_preserve_accepted_coverage(self):
        before = self.reading(self.good)['collections']
        self.rows['extra'] = dict(self.rows.pop('rent'), id='extra')
        first = self.scan(self.good)
        self.assertIn('Missing collections (1) · rent', self.reading(first)['issues'])
        self.assertEqual(self.reading(first)['collections'], before)
        saved, self.doc = self.doc, None
        offline = self.scan(first)
        self.assertEqual(self.reading(offline)['collections'], before)
        self.doc = saved
        still_bad = self.scan(offline)
        self.assertEqual(self.reading(still_bad)['runs'], 3)
        self.rows['rent'] = dict(self.rows['extra'], id='rent', first='1999-01', periods=5, rows=15)
        ok = self.scan(still_bad)
        self.assertNotIn('issues', self.reading(ok))
        self.assertEqual(len(self.reading(ok)['collections']), 3)
        self.assertEqual(len(ok['recovered']), 1)

    def test_same_count_shorter_coverage_or_one_older_check(self):
        for change in [dict(first='2001-01'), dict(last='2002-01'), dict(periods=3),
                       dict(rows=11), dict(checked='2026-12-14T00:00:00Z')]:
            with self.subTest(change=change):
                self.rows['rent'] = dict(self.rows['jobs'], id='rent', **change)
                self.assertIn('rent', self.reading(self.scan(self.good))['issues'][0])

    def test_require_uniform_digest_format_when_archive_is_sealed(self):
        self.rows['jobs']['archive_sha256'] = 'a' * 64
        self.assertIn('issues', self.reading(self.scan(self.good)))
        self.rows['rent']['archive_sha256'] = 'b' * 64
        sealed = self.scan(self.good)
        self.assertNotIn('issues', self.reading(sealed))
        self.assertIn('checksum', self.reading(sealed)['scope'])
        for row in self.rows.values():
            del row['archive_sha256']
        self.assertIn('Archive checksums disappeared', self.reading(self.scan(sealed))['issues'])
        self.rows['jobs']['archive_sha256'] = 'bad'
        self.assertIn('issues', self.reading(self.scan(self.good)))


class RetainedCaptures(unittest.TestCase):
    def setUp(self):
        self.tool = sample()
        self.tool['id'] = 'statusledger'
        self.url = 'https://coolcode.ca/statusledger/data/index.json'
        self.tool['data_info']['probes'] = [
            dict(url=self.url, label='Last check', value='2026-12-12', path=['captures',0,'captured_at'])]

    def verify(self, days, previous=None):
        def read(url):
            if url == CATALOGUE_URL:
                return [self.tool]
            self.assertEqual(url,self.url)
            return {'retention_captures':3,'captures':[
                dict(captured_at=f'2026-12-{day:02d}T12:00:00Z',file=f'202612{day:02d}T120000Z.json')
                for day in days]}
        return run([self.tool], LATER, previous, read)

    def test_mid_window_substitution_retains_last_good_then_rolls_normally(self):
        first=self.verify([12,11,10])
        altered=self.verify([13,12,10],first)
        def reading(report):
            return report['tools'][0]['checks'][0]
        self.assertIn('capture missing',reading(altered)['issues'][0])
        self.assertEqual(reading(altered)['captures'],reading(first)['captures'])
        self.assertEqual(reading(altered)['baseline'],reading(first)['baseline'])
        restored=self.verify([13,12,11],altered)
        self.assertNotIn('issues',reading(restored))
        self.assertEqual(len(restored['recovered']),1)
        self.assertNotIn('issues',reading(self.verify([16,15,14],restored)))
        self.assertIn('Fewer saved',reading(self.verify([15,14],restored))['issues'][0])

    def test_relabelled_same_time_and_missing_count(self):
        from integrity_monitor import capture_history
        r=dict(capturedAt='2026-12-11T00:00:00Z',file='abc',sha256='a'*64,count=10)
        saved=capture_history(dict(captures=[r]),[],[])
        for change in (dict(count=11),dict(sha256='b'*64),dict(file='def')):
            issues=[]
            capture_history(dict(captures=[dict(r,**change)]),saved,issues)
            self.assertEqual(len(issues),1)
