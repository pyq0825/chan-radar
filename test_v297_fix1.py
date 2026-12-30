import unittest,pandas as pd
from research_v297_fix1 import indicators,regime,stats
class Tests(unittest.TestCase):
 def test_causal(self):
  dates=pd.bdate_range('2024-01-01',periods=150);c=list(range(100,250));d=pd.DataFrame(dict(date=dates,open=c,high=[x+1 for x in c],low=[x-1 for x in c],close=c));a=indicators(d);b=indicators(d.iloc[:-1]);self.assertEqual(regime(a,dates[-1],dates),regime(b,dates[-1],dates));self.assertTrue(regime(a,dates[-1],dates).startswith('up'));self.assertEqual(regime(b.iloc[:-1],dates[-1],dates),'unknown')
 def test_stats(self):
  r=stats([dict(net=2,period='early',reason='time_cap'),dict(net=-1,period='middle',reason='stop')]);self.assertEqual(r['mean'],.5);self.assertEqual(r['without_best'],-1);self.assertIsNone(r['worst']);self.assertFalse(r['adequate'])

 def test_sources(self):
  from research_v297_fix1 import INDICES,SOURCES
  self.assertEqual(INDICES['000985.SH'],'sh.000985');self.assertNotIn('880003',INDICES);self.assertEqual(len(SOURCES),3)
 def test_fallback(self):
  from research_v297_fix1 import load_index
  from unittest.mock import patch
  from tempfile import TemporaryDirectory
  from pathlib import Path
  dates=pd.bdate_range('2024-01-01','2026-12-25');d=pd.DataFrame(dict(date=dates,open=100,high=101,low=99,close=100))
  def run(args,**kwargs):
   if args[-1]=='baostock':raise TimeoutError()
   d.to_csv(args[-2],index=False)
  with TemporaryDirectory() as folder:
   with patch('research_v297_fix1.subprocess.run',side_effect=run):
    frame,status=load_index('000985.SH',Path(folder));self.assertEqual(status,'ok (sina)')
   with patch('research_v297_fix1.subprocess.run',side_effect=TimeoutError()):
    frame,status=load_index('000985.SH',Path(folder));self.assertEqual(status,'cached after failure')
