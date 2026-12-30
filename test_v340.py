import unittest
from resonance_v340 import analyze_resonance

def group(day,side='B',price=5):return dict(confirmed=day,side=side,types=[side+'3_candidate'],stroke_index=0,evidence=[dict(price=price)])
def level(n,groups,trend=None):return dict(level=n,trade_groups=groups,movement_events=[] if trend is None else [dict(event='created',confirmed='01',trend=trend)])
def bars(n):return [dict(day=f'{i:02}',low=10,high=15) for i in range(1,n+1)]
class Tests(unittest.TestCase):
 def test_async(self):
  l=[level(0,[group('07')]),level(1,[group('01')],'up_trend_proxy')];r=analyze_resonance(l,bars(10))['windows'];self.assertEqual(r['5']['events'][-1]['classification'],'single');self.assertEqual(r['10']['events'][-1]['classification'],'resonance');self.assertTrue(r['10']['events'][-1]['aligned'])
 def test_conflict(self):
  r=analyze_resonance([level(0,[group('03')]),level(1,[group('03','S',20)])],bars(5))['windows']['5'];self.assertEqual(r['counts']['conflict'],2)
 def test_invalidation(self):
  b=bars(5);b[1]['low']=4;r=analyze_resonance([level(0,[group('01')]),level(1,[group('03')])],b)['windows']['5'];self.assertEqual(r['events'][-1]['classification'],'single');self.assertEqual(r['audit'][0]['reason'],'extreme_breached')
 def test_prefix(self):
  l=[level(0,[group('02'),group('08')]),level(1,[group('04')])];full=analyze_resonance(l,bars(12))['windows']['10'];short=analyze_resonance(l,bars(6))['windows']['10'];self.assertEqual(short['events'],[x for x in full['events'] if x['day']<='06']);self.assertEqual(short['audit'],[x for x in full['audit'] if x['day']<='06'])
 def test_unknown(self):
  r=analyze_resonance([level(0,[group('01')])],bars(3))['windows']['5'];self.assertEqual(r['events'][0]['higher_trend'],'unknown')
