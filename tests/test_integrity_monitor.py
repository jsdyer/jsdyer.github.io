import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from integrity_monitor import run, CATALOGUE_URL, check_catalogue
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

    def test_real_catalogue_checks_point_to_published_files(self):
        tools=json.loads((Path(__file__).resolve().parents[1]/'data/tools.json').read_text())
        paths={p['url'].removeprefix('https://coolcode.ca/') for tool in tools
               for p in tool['data_info'].get('probes', [])}
        self.assertFalse(CHECKS.keys()-paths)
        self.assertFalse(SUPPORTED-{tool['id'] for tool in tools})
        for tool in tools:
            for p in tool['data_info'].get('probes', []):
                check_url(p['url'])
