import unittest,math
from chan_core_v300 import Bar,analyze,confirmed_pivots,Pivot
class Tests(unittest.TestCase):
 def test_prefix(self):
  # Synthetic fixture tests causal stability only, not market performance.
  bars=[Bar(f'{i:04}',100+10*math.sin(i/4)+i*.01+1,100+10*math.sin(i/4)+i*.01-1) for i in range(360)]
  full=analyze(bars)
  self.assertGreater(len(full['levels'][0]['pivots']),4)
  for n in (50,100,150,250):
   old=analyze(bars[:n]);cut=bars[n-1].time
   for a,b in zip(old['levels'],full['levels']):
    for k in ('pivots','strokes','zones','signals'):
     self.assertEqual(a[k],[x for x in b[k] if x['confirmed']<=cut])
 def test_empty(self):self.assertEqual(analyze([])['levels'][0]['pivots'],[])
 def test_pending(self):
  p=[Pivot('bottom',10,0,'0','1'),Pivot('bottom',9,2,'2','3'),Pivot('top',15,6,'6','7')];r=confirmed_pivots(p);self.assertEqual(len(r),1);self.assertEqual(r[0].price,9);self.assertEqual(r[0].confirmed,'7')
 def test_structure(self):
  from chan_core_v300 import structures
  prices=[10,20,12,18,23,25,22,27];p=[Pivot('bottom' if i%2==0 else 'top',v,i*4,str(i),str(i+1)) for i,v in enumerate(prices)]
  z=structures(p);self.assertGreater(len(z['zones']),0);self.assertEqual(len(z['strokes']),7)
 def test_market_missing(self):
  from unittest.mock import patch
  import research_v300 as m,json
  from tempfile import TemporaryDirectory
  from pathlib import Path
  with TemporaryDirectory() as folder,patch.object(m,'ROOT',Path(folder)),patch.object(m.market,'load_index',return_value=(None,'unavailable')):
   m.main();d=json.loads((Path(folder)/'site/research_v300.json').read_text());self.assertEqual(len(d),4);self.assertTrue(all(x['analysis'] is None for x in d.values()))
