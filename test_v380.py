import unittest
from quality_v380 import grade,lifecycle

def level(n,side='B',day='03'):return dict(level=n,trade_groups=[dict(side=side,confirmed=day,types=[side+'3'],evidence=[dict(time='01')])])
class Tests(unittest.TestCase):
 def test_grades(self):
  d=['01','02','03'];self.assertEqual(grade({'a':[level(0)]},d)[0]['grade'],'C');self.assertEqual(grade({'a':[level(0)],'b':[level(0)]},d)[0]['grade'],'B');self.assertEqual(grade({'a':[level(0)],'b':[level(1)]},d)[0]['grade'],'A')
 def test_conflict(self):self.assertTrue(all(x['grade']=='conflict' for x in grade({'a':[level(0)],'b':[level(1,'S')]},['01','02','03'])))
 def test_no_future(self):
  p={'a':[level(0,day='02')],'b':[level(1,day='03')]};r=grade(p,['01','02','03']);self.assertEqual(r[0]['grade'],'C');self.assertEqual(r[1]['grade'],'C')
 def test_lifecycle(self):
  a=dict(start='01',end='02',issued='03');b=dict(start='01',end='04',issued='05');r=lifecycle([dict(a,event='candidate'),dict(a,event='confirmed'),dict(b,event='candidate')]);self.assertEqual(r['pending'],1);self.assertEqual(r['confirmation_rate'],100)
 def test_empty(self):self.assertEqual(grade({},[]),[]);self.assertIsNone(lifecycle([])['confirmation_rate'])
