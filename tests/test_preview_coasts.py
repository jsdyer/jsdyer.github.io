from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from import_preview_coasts import lows, tides


class Coasts(unittest.TestCase):
    def test_tides_use_relative_height_and_first_true_extreme(self):
        start = datetime(2026,6,15,7,tzinfo=timezone.utc)
        rows = [dict(eventDate=(start+timedelta(minutes=i*15)).isoformat(),
                     timeSeriesId='p',qcFlagCode='2',value=-.1) for i in range(97)]
        rows[2]['value']=1.04
        rows[3]['value']=1.05
        sample=tides(rows[::-1],start,'p')
        self.assertEqual(sample['levels'][:4],[0,0,11,12])
        self.assertEqual((sample['low'],sample['high']),(0,3))
        for bad in [rows[1:],rows+rows[:1]]:
            with self.assertRaises(ValueError):
                tides(bad,start,'p')

    def test_lows_preserve_zero_estimates_and_gaps(self):
        def row(d,value,flag=None):
            return dict(properties=dict(CLIMATE_IDENTIFIER='station',STATION_NAME='Test',
                LOCAL_DATE=f'2025-07-{d:02}',MIN_TEMPERATURE=value,MIN_TEMPERATURE_FLAG=flag))
        series=lows([row(1,0),row(3,-2,'E'),row(4,0,'M')],'station',2025)['readings']
        self.assertEqual(len(series),184)
        self.assertEqual(series[:4],[[0,None],None,[-2,'E'],None])
        with self.assertRaises(ValueError):
            lows([row(1,1),row(1,2)],'station',2025)
