import unittest
from research_v430 import study
class Tests(unittest.TestCase):
 def test_empty(self):self.assertTrue(all(r['n']==0 for r in study([],[],set())))
 def test_return(self):
  bars=[dict(day=f'2024-01-{i:02}',open=100+i,close=100+i) for i in range(1,25)];e=dict(time='2024-01-01 15:00',frames=['D'],classification='single_frame');r=study(bars,[e],set());a=next(x for x in r if x['cohort']=='all' and x['horizon']==5 and x['period']=='all');self.assertEqual(a['n'],1);self.assertAlmostEqual(a['mean'],100*(107/102-1)-.2);self.assertIsNone(a['without_best'])
 def test_missing_calendar(self):
  e=dict(time='2024-01-01 15:00',frames=['D'],classification='single_frame');self.assertEqual(study([], [e],set())[0]['missing_calendar'],1)
 def test_overlap(self):
  bars=[dict(day=f'2024-01-{i:02}',open=100,close=100) for i in range(1,25)];events=[dict(time=f'2024-01-{i:02} 15:00',frames=['D'],classification='single_frame') for i in (1,2)];r=study(bars,events,set())[0];self.assertEqual(r['n'],2);self.assertEqual(r['independent_n'],1)
