import unittest,pandas as pd
from research_v297 import indicators,regime,stats
class Tests(unittest.TestCase):
 def test_causal(self):
  dates=pd.bdate_range('2024-01-01',periods=150);c=list(range(100,250));d=pd.DataFrame(dict(date=dates,open=c,high=[x+1 for x in c],low=[x-1 for x in c],close=c));a=indicators(d);b=indicators(d.iloc[:-1]);self.assertEqual(regime(a,dates[-1],dates),regime(b,dates[-1],dates));self.assertTrue(regime(a,dates[-1],dates).startswith('up'));self.assertEqual(regime(b.iloc[:-1],dates[-1],dates),'unknown')
 def test_stats(self):
  r=stats([dict(net=2,period='early',reason='time_cap'),dict(net=-1,period='middle',reason='stop')]);self.assertEqual(r['mean'],.5);self.assertEqual(r['without_best'],-1);self.assertIsNone(r['worst']);self.assertFalse(r['adequate'])
