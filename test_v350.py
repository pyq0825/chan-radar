import unittest
from backtest_v350 import evaluate,study

def bars(n):return [dict(day=f'{i:02}',open=100+i,close=100+i) for i in range(n)]
class Tests(unittest.TestCase):
 def test_next_open(self):
  r=evaluate(bars(10),[dict(day='01',side='B')],5);t=r['trades'][0];self.assertEqual((t['entry'],t['exit']),('02','07'));self.assertAlmostEqual(t['net'],100*(107/102-1-.002))
 def test_pending(self):self.assertEqual(evaluate(bars(5),[dict(day='03',side='B')],5)['pending'],1)
 def test_sell(self):self.assertLess(evaluate(bars(10),[dict(day='01',side='S')],5)['mean'],0)
 def test_dedup(self):self.assertEqual(evaluate(bars(10),[dict(day='01',side='B')]*2,5)['n'],1)
 def test_empty(self):self.assertIsNone(evaluate(bars(10),[],5)['mean'])
 def test_conflict_filter(self):
  rows=study(bars(30),dict(levels=[]),dict(windows={'10':dict(events=[dict(day='01',side='B',classification='conflict'),dict(day='02',side='B',classification='single')])}));d={r['cohort']:r['n'] for r in rows if r['side']=='B' and r['horizon']==5};self.assertEqual(d['10_all'],2);self.assertEqual(d['10_filtered'],1)
