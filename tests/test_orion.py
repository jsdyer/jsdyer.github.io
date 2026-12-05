import json
import unittest
from pathlib import Path


class SkyComparison(unittest.TestCase):
    def test_geometry_and_sampling(self):
        data=json.loads((Path(__file__).resolve().parents[1]/'connections/orion/samples.json').read_text())
        west,east=data['sites']
        self.assertEqual(data['step'],6)
        self.assertEqual([west['offset'],east['offset']],[-7,-4])
        # Independent ERFA pnm06a, gst06a, hd2ae reference, UT1 approximately UTC.
        for site,i,alt,az in [(west,10,-2.1991166,95.6705970),(east,40,34.0001044,145.5960086)]:
            self.assertEqual(len(site['points']),121)
            self.assertAlmostEqual(site['points'][i][0],alt,places=4)
            self.assertAlmostEqual(site['points'][i][1],az,places=4)
            self.assertTrue(all(-17<=a<=48 and 75<=b<=285 for a,b in site['points']))
