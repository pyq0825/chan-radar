import unittest
from research_v510 import universe,events,stats,summarize,validate_history
class Tests(unittest.TestCase):
 def test_pool(self):self.assertEqual(len(universe()),89)
 def test_empty(self):self.assertEqual(stats([])['n'],0);self.assertIsNone(stats([])['mean'])
 def test_top_stock(self):
  a=dict(code='000001',net=5,drawdown=-1,entry='2024-01-01',exit='2024-01-08');b=dict(a,code='000002',net=-1);self.assertEqual(stats([a,b])['without_top_stock'],-1)
 def test_overlap(self):
  a=dict(code='000001',net=1,drawdown=-1,entry='2024-01-01',exit='2024-01-08');self.assertEqual(stats([a,dict(a,entry='2024-01-02')])['nonoverlap_n'],1)
 def test_core(self):
  from datetime import date,timedelta
  bars=[dict(day=(date(2024,1,1)+timedelta(days=i)).isoformat(),open=100,high=101+i%9,low=99+i%9,close=100+i%9) for i in range(100)];self.assertEqual(set(events(bars)),{'B_v330','C_v380','D_daily_shadow'})
 def test_short_history(self):self.assertRaises(ValueError,validate_history,[])
