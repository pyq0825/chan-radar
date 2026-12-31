import unittest,tempfile,json
from pathlib import Path
from market_v500_fix3 import month_tasks,merge,atomic_json
class Tests(unittest.TestCase):
 def test_missing(self):self.assertEqual(month_tasks(['2024-01-02','2024-01-03','2024-02-01'],{'2024-01-02'}),[('2024-01','2024-01-03','2024-01-03',1),('2024-02','2024-02-01','2024-02-01',1)])
 def test_merge(self):
  a={'time':'2024-01-02 09:45','close':1};b=dict(a,close=2);c=dict(a,time='2024-01-03 09:45');self.assertEqual(merge([a],[b,c]),[a,c])
 def test_empty(self):self.assertEqual(merge([],[]),[]);self.assertEqual(month_tasks(['2024-01-02'],['2024-01-02']),[])
 def test_checkpoint(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'state.json';atomic_json(p,{'a':1});atomic_json(p,{'a':2});self.assertEqual(json.loads(p.read_text()),{'a':2})
