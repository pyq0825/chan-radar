import unittest
from research_v500 import chart,study
class Tests(unittest.TestCase):
 def test_empty_chart(self):self.assertEqual(chart([])['bars'],[])
 def test_chart(self):
  bars=[dict(day=f'2024-01-{i:02}',open=100,high=101,low=99,close=100) for i in range(1,25)];r=chart(bars);self.assertEqual(len(r['bars']),24);self.assertEqual(len(r['levels']),3)
 def test_no_data(self):self.assertTrue(all(x['n']==0 for x in study([],[],set())))
