import unittest
from research_v520 import analyze
class Test(unittest.TestCase):
 def test_cohorts(self):
    def t(g,d):return dict(code='000001',day=d,group=g,scope='all',horizon=5,types=['B2'],net=-1,entry=d,exit=d,drawdown=-2)
    doc=dict(universe=['000001'],progress={},stocks={'000001':dict(status='ok',trades=[t('B_v330','2024-01-02'),t('C_v380','2024-01-02'),t('C_v380','2024-01-03')])})
    r=analyze(doc); rows=[x for x in r['rows'] if x['left']=='B_v330' and x['right']=='C_v380' and x['scope']=='all' and x['horizon']==5 and x['year']==x['kind']=='all']; self.assertEqual([x['n'] for x in rows],[1,0,1]);self.assertFalse(any(x['left']=='A_official' for x in r['rows']))
 def test_empty(self):
    r=analyze(dict(universe=['x'],stocks={'x':dict(status='failed',error='coverage')},progress={}));self.assertEqual(r['failed'][0]['code'],'x');self.assertTrue(all(x['n']==0 for x in r['rows']))
