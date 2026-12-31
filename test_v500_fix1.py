import unittest
from market_v500_fix1 import check_minutes
from interface_v410 import SLOTS
from research_v500_fix1 import study
class TestFix(unittest.TestCase):
 def test_verified(self):
  b=dict(day='2026-12-25',open=100,high=101,low=99,close=100);rows=[dict(time=b['day']+' '+t,open=100,high=101,low=99,close=100) for t in SLOTS];self.assertEqual(len(check_minutes(rows,[b])[0]),16);self.assertEqual(check_minutes(rows,[])[0],[]);self.assertEqual(check_minutes(rows,[dict(b,close=90)])[0],[])
 def test_partial(self):self.assertEqual(check_minutes([],[]),([],[]))
 def test_empty(self):self.assertEqual(study([],[],set())[0]['n'],0)
 def test_normalize(self):
  import pandas as pd
  from market_v500_fix1 import normalize
  d=pd.DataFrame([dict(day='2026-12-25 09:45:00',open=100,high=101,low=99,close=100)]);self.assertEqual(normalize(d)[0]['time'],'2026-12-25 09:45')
