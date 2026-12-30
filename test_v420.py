import unittest,tempfile
from pathlib import Path
from research_v420 import candidates,analyze_rows,write,read_bars,ASOF
class Tests(unittest.TestCase):
 def test_empty(self):self.assertEqual(analyze_rows([],[])['candidates'],[])
 def test_candidates(self):
  e=dict(side='B',classification='single_frame',evidence=[dict(types=['B3_candidate'])]);self.assertEqual(candidates([e]),[e]);self.assertEqual(candidates([dict(e,classification='conflict')]),[])
 def test_cache(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.csv';r=dict(time='2026-12-25 09:45',open=1,high=2,low=1,close=2);write(p,[r]);self.assertEqual(read_bars(p,ASOF),[r]);self.assertEqual(analyze_rows([r],[])['coverage']['15']['bars'],0)
 def test_daily(self):
  e=dict(time='2026-12-25 15:00',side='B',frame='D',types=['B2_candidate']);self.assertEqual(len(analyze_rows([], [e])['candidates']),1)
