"""Data Drawer probes use local fixtures. No access to a sibling repo or network."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import expansion_imports as e
from import_checks import check_import
from index_checks import rule

STAMP = '2026-12-17T10:00:00Z'
ROOT = 'https://coolcode.ca/datadrawer/'
REVIEW = ROOT + 'revisions/index.json'
CLIMATE = ROOT + 'deep-climate/records.json'


def revisions():
    editions = dict(changed=2, same=5, coverage=1, editions=2,
                    first='a'*64, last='b'*64, file='2020s.json')
    entry = dict(name='Emissions', rate='year', unit='Mt CO₂e', url='https://www.canada.ca/',
                 publisher='ECCC', default='canada', periods={'2020-01':editions})
    return dict(checked=STAMP, count=1, numeric=1, changes=2, drawers=dict(caemissions=entry))


def status():
    rows = {}
    for key, (first, step, width, unit, table) in e.DRAWER_GRIDS.items():
        periods = 2
        if step:
            periods = 8 if key == 'wasteearlier' else 35 if key == 'caemissions' else 2
            year, month = divmod(int(first[:4])*12 + step*(periods-1), 12)
            last = f'{year}-{month+1:02d}'
        else:
            periods, last = {'dayminutes': (1,'2022-01'), 'socialtime': (2,'2022-01'),
                             'wastediversion': (5,'2024-01')}[key]
        n = 1343 if width is None else width * periods - int(key.startswith('onbuilding'))
        rows[key] = dict(id=key, first=first, last=last, periods=periods, rows=n, interval_months=step,
                         minimum_periods=1, complete_history=True, unit=unit, archive_sha256='c'*64,
                         period={1:'month', 3:'quarter'}.get(step,'year'),
                         feed=f'https://www150.statcan.gc.ca/n1/tbl/csv/{table}-eng.zip')
    rows['dayminutes']['years'] = [2022]
    rows['socialtime']['years'] = [1986,2022]
    rows['caemissions'].update(name='Emissions', url='https://www.canada.ca/', publisher='ECCC', default='canada')
    return dict(attempted=STAMP, drawers=rows)


class DrawerExpansion(unittest.TestCase):
    def test_revision_totals_hashes_and_coverage(self):
        d = revisions()
        self.assertFalse(check_import('datadrawer', REVIEW, d))
        for attr, value in [('changes',1), ('numeric',True), ('count',2), ('checked','2026-01-01')]:
            self.assertTrue(check_import('datadrawer', REVIEW, dict(d, **{attr:value})))
        for delta in [dict(editions=1), dict(first='b'*64), dict(first='z'*64), dict(coverage=-1),
                      dict(changed=1), dict(same=True), dict(file='../2020s.json')]:
            altered = deepcopy(d)
            altered['drawers']['caemissions']['periods']['2020-01'].update(delta)
            self.assertTrue(check_import('datadrawer', REVIEW, altered))
        # A genuine reversion still has three editions but no net changes.
        d['drawers']['caemissions']['periods']['2020-01'].update(first='b'*64, editions=3, coverage=0, changed=0)
        d.update(changes=0, numeric=0)
        self.assertFalse(check_import('datadrawer', REVIEW, d))

    def test_revisions_pair_with_same_status_build(self):
        path, _, check = rule('datadrawer', REVIEW)
        self.assertEqual(path, ROOT+'data/status.json')
        self.assertIsNone(rule('other', REVIEW))
        d, s = revisions(), status()
        self.assertTrue(check(d, s))
        self.assertFalse(check(d, dict(s, attempted='2026-12-17T10:00:01Z')))
        for change in [dict(rate='month'), dict(default='other'), dict(unit='kg'), dict(url='https://example.org/')]:
            altered = deepcopy(d)
            altered['drawers']['caemissions'].update(change)
            self.assertFalse(check(altered, s))
        versions = d['drawers']['caemissions']['periods']
        versions['2020-01']['file'] = '2020.json'
        self.assertFalse(check(d, s))
        versions['2025-01'] = versions.pop('2020-01')
        versions['2025-01']['file'] = '2020s.json'
        self.assertFalse(check(d, s))

    def test_collection_dimensions_units_and_irregular_surveys(self):
        d, s = revisions(), status()
        for key in e.DRAWER_GRIDS:
            bad = deepcopy(s)
            bad['drawers'][key]['rows'] -= 1
            self.assertFalse(e.drawer_coverage(d, bad), key)
        for key, change in [('cametals', dict(unit='kilograms')), ('camineraltrade', dict(feed='https://example.org/')),
                            ('debtservice', dict(last='1990-05')), ('socialtime',dict(years=[2022,1986])),
                            ('wastediversion',dict(last='2023-01')),
                            ('onbuildingenergy',dict(periods=3, rows=35, last='2023-01'))]:
            bad = deepcopy(s)
            bad['drawers'][key].update(change)
            self.assertFalse(e.drawer_coverage(d, bad))
        s['drawers']['cametals'].update(periods=3, last='2020-03', rows=42)
        self.assertTrue(e.drawer_coverage(d, s))

    def test_independent_age_scales_count_temperatures_not_bags(self):
        doc = dict(checked=STAMP[:10], schema=1, count=3)
        pins = {}
        for key, samples in [('gas',[[-51,367.2,.5],[12,285.4,.3]]),
                             ('ice',[[1,0,-50,None,None],[2,.55,45,-435,0]])]:
            source = {'modified':'2024-08-16','study':key}
            doc[key] = dict(source=source, rows=samples, count=2 if key=='gas' else 1,
                            digest=e.fingerprint(samples))
            pins[key] = (e.fingerprint(source), doc[key]['digest'])
        with patch.dict(e.ICE_PINS, pins):
            self.assertFalse(check_import('datadrawer', CLIMATE, doc))
            for delta in [dict(checked='2024-01-01'), dict(count=4), dict(schema=True)]:
                self.assertTrue(check_import('datadrawer', CLIMATE, dict(doc, **delta)))
            stale = deepcopy(doc)
            stale['ice']['rows'][0][-1] = 0
            stale['ice']['digest'] = e.fingerprint(stale['ice']['rows'])
            self.assertTrue(check_import('datadrawer', CLIMATE, stale))
            doc['gas']['rows'].reverse()
            doc['gas']['digest'] = e.fingerprint(doc['gas']['rows'])
            e.ICE_PINS['gas'] = (pins['gas'][0], doc['gas']['digest'])
            self.assertTrue(check_import('datadrawer', CLIMATE, doc))
