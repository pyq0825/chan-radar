import unittest
from interface_v410 import SLOTS,aggregate,integrate,signals,read_bars
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
class Tests(unittest.TestCase):
 def bars(self):return [dict(time='2026-12-24 '+t,open=100+i,close=101+i,high=102+i,low=99+i) for i,t in enumerate(SLOTS)]
 def test_sessions(self):
  a,m=aggregate(self.bars(),60);self.assertEqual([x['time'][11:] for x in a],['10:30','11:30','14:00','15:00']);self.assertEqual(a[0]['open'],100);self.assertEqual(a[0]['close'],104);self.assertEqual(m,0)
 def test_incomplete(self):self.assertEqual(aggregate(self.bars()[:-1],30),([],1))
 def test_join(self):
  a=dict(time='2026-12-24 15:00',side='B',frame='D');b=dict(a,frame='15');self.assertEqual(integrate([a,b])[0]['classification'],'daily_intraday');self.assertEqual(integrate([a,dict(b,side='S')])[0]['classification'],'conflict')
 def test_no_future(self):
  a=dict(time='2026-12-24 15:00',side='B',frame='D');b=dict(a,time='2026-12-25 15:00',frame='15');self.assertEqual(integrate([a,b])[0],integrate([a])[0])
 def test_read(self):
  with TemporaryDirectory() as folder:
   p=Path(folder)/'x.csv';p.write_text('time,open,high,low,close\n2026-12-24 09:45,10,11,9,10\n2026-12-25 09:45,10,11,9,10\n');self.assertEqual(len(read_bars(p,datetime(2026,12,24,15))),1)
 def test_core_empty(self):self.assertEqual(signals([],15)[0],[])

 def test_pipeline(self):
  import research_v410 as m,json,csv
  from unittest.mock import patch
  with TemporaryDirectory() as folder:
   root=Path(folder);(root/'site').mkdir();(root/'data/v410_intraday').mkdir(parents=True)
   e=dict(day='2026-12-24',side='B',grade='B',evidence=[dict(types=['B3_candidate'])]);(root/'site/research_v380.json').write_text(json.dumps({'000001.SH':dict(status='ok',events=[e])}))
   with (root/'data/v410_intraday/000001.SH.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=['time','open','high','low','close']);w.writeheader();w.writerows(self.bars())
   with patch.object(m,'ROOT',root):m.main()
   d=json.loads((root/'site/research_v410.json').read_text());self.assertEqual(d['indices']['000001.SH']['coverage']['60']['bars'],4);self.assertEqual(d['indices']['000300.SH']['coverage']['15']['status'],'waiting_for_15m_csv');self.assertEqual(d['decision'],'DO_NOT_PROMOTE')
