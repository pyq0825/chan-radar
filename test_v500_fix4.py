import unittest
from market_v500_fix4 import aggregate5,market_code,collect
class Tests(unittest.TestCase):
 def bar(self,t):return dict(datetime='2024-01-02 '+t,open=100,high=102,low=99,close=101)
 def test_market(self):self.assertEqual(market_code('000001.SH'),(1,'000001'));self.assertEqual(market_code('399006.SZ'),(0,'399006'));self.assertRaises(ValueError,market_code,'600000.SH')
 def test_aggregation(self):
  r=aggregate5([self.bar(t) for t in ('09:35','09:40','09:45','09:50','13:05','13:10','13:15')]);self.assertEqual([x['time'][-5:] for x in r],['09:45','13:15']);self.assertEqual(r[0]['high'],102)
 def test_duplicate(self):self.assertEqual(len(aggregate5([self.bar(t) for t in ('09:35','09:40','09:45','09:45')])),1)
 def test_conflict(self):self.assertEqual(aggregate5([self.bar(t) for t in ('09:35','09:40','09:45')]+[dict(self.bar('09:45'),close=100)]),[])
 def test_repeat(self):
  a=self.bar('09:35')
  class API:
   def get_index_bars(self,*args):return [a]
  r,m=collect(API(),'000001.SH',3,0);self.assertEqual(m['stop'],'repeated_page');self.assertEqual(len(r),1)
