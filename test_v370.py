import unittest
from structure_v370 import reversal_segments,compare,candidate_events

def pivots():return [dict(kind='bottom' if i%2==0 else 'top',price=v,time=f'{i:02}',confirmed=f'{i:02}') for i,v in enumerate([1,5,2,8,4,6,3,7,1])]
class Tests(unittest.TestCase):
 def test_reversal(self):
  p=pivots();r=reversal_segments(p);self.assertGreater(len(r),0);self.assertEqual(r[0]['end'],'03');self.assertEqual(r[0]['confirmed'],'08')
 def test_prefix(self):
  p=pivots();r=reversal_segments(p)
  for n in range(1,len(p)+1):self.assertEqual(reversal_segments(p[:n]),[x for x in r if x['confirmed']<=p[n-1]['confirmed']])
 def test_compare(self):
  a=dict(start='01',end='03',direction='up',confirmed='05');b=dict(a,confirmed='04');r=compare([a],[b],[f'{i:02}' for i in range(10)]);self.assertEqual(r['matches'][0]['days_saved'],1)
 def test_candidate(self):
  p=pivots();r=candidate_events(p,[],lambda s,e,d:(3,True) if e==5 else None);self.assertEqual(r[0]['event'],'candidate');self.assertEqual(r[0]['observed'],'05')
 def test_empty(self):self.assertEqual(reversal_segments([]),[])
