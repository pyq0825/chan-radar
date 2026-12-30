import unittest,pandas as pd
from research_v299 import indicators,regime,stats
class Tests(unittest.TestCase):
 def test_causal(self):
  dates=pd.bdate_range('2024-01-01',periods=150);c=list(range(100,250));d=pd.DataFrame(dict(date=dates,open=c,high=[x+1 for x in c],low=[x-1 for x in c],close=c));a=indicators(d);b=indicators(d.iloc[:-1]);self.assertEqual(regime(a,dates[-1],dates),regime(b,dates[-1],dates));self.assertTrue(regime(a,dates[-1],dates).startswith('up'));self.assertEqual(regime(b.iloc[:-1],dates[-1],dates),'unknown')
 def test_stats(self):
  r=stats([dict(net=2,period='early',reason='time_cap'),dict(net=-1,period='middle',reason='stop')]);self.assertEqual(r['mean'],.5);self.assertEqual(r['without_best'],-1);self.assertIsNone(r['worst']);self.assertFalse(r['adequate'])

 def test_sources(self):
  from research_v299 import INDICES,SOURCES
  self.assertEqual(INDICES['000985.SH'],'sh.000985');self.assertNotIn('880003',INDICES);self.assertEqual(len(SOURCES),3)
 def test_fallback(self):
  from research_v299 import load_index
  from unittest.mock import patch
  from tempfile import TemporaryDirectory
  from pathlib import Path
  dates=pd.bdate_range('2024-01-01','2026-12-25');d=pd.DataFrame(dict(date=dates,open=100,high=101,low=99,close=100))
  def run(args,**kwargs):
   if args[-1]=='baostock':raise TimeoutError()
   d.to_csv(args[-2],index=False)
  with TemporaryDirectory() as folder:
   with patch('research_v299.subprocess.run',side_effect=run):
    frame,status=load_index('000985.SH',Path(folder));self.assertEqual(status,'ok (sina)')
   with patch('research_v299.subprocess.run',side_effect=TimeoutError()):
    frame,status=load_index('000985.SH',Path(folder));self.assertEqual(status,'cached after failure')

 def test_api_compat(self):
  from research_v299 import ak_api
  from types import SimpleNamespace
  self.assertEqual(ak_api(SimpleNamespace(new=1,old=2),'new','old'),1)
  self.assertEqual(ak_api(SimpleNamespace(old=2),'new','old'),2)
 def test_joint(self):
  import json
  from pathlib import Path
  from research_v299 import joint_analysis,INDICES
  records=json.loads((Path(__file__).parent/'site/research_v297.json').read_text())['records']
  for r in records:r['env']={k:r['env'].get(k,'unknown') for k in INDICES}
  result=joint_analysis(records);keys=[(r['period'],r['code'],r['day'],r['strategy']) for r in result['joint_records']]
  self.assertEqual(len(keys),len(set(keys)));self.assertGreater(result['joint_days'],0)
  for r in result['joint_records']:
   self.assertEqual(r['confirm'],max(x['confirm'] for x in records if x['period']==r['period'] and x['code']==r['code'] and x['confirm'][:10]==r['day']))

 def test_compare(self):
  from research_v299 import compare_daily
  from tempfile import TemporaryDirectory
  from pathlib import Path
  with TemporaryDirectory() as folder:
   h=Path(folder)/'h.csv';c=Path(folder)/'c.csv';r=[dict(period='early',code='000001',day='2025-01-02',paths=['A0'],strategy='S1')]
   self.assertEqual(compare_daily(r,h,c)['status'],'waiting_for_v281_exports')
   h.write_text('period,code,day\nearly,000001,2025-01-02\n');c.write_text(h.read_text())
   self.assertEqual(compare_daily(r,h,c)['counts'],{'both':1})
   h.write_text('period,code,day\n');c.write_text('period,code,day\n')
   self.assertEqual(compare_daily(r,h,c)['counts'],{'unverified':1})
