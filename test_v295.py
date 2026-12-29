import unittest
from research_v295 import validate_baseline,compare,PERIODS
class T(unittest.TestCase):
    def fixture(self):return dict(date='2026-12-25',days=120,pool=list(map(str,range(100))),processed=100,success=99,errors=[{'code':'99'}],params={'A0':{}},details=[])
    def test_guard(self):
        d=self.fixture();self.assertEqual(len(validate_baseline(d,{'A0':{}})),100)
        with self.assertRaises(ValueError):validate_baseline(d,{'A0':{'cost':3}})
        d['processed']=25
        with self.assertRaises(ValueError):validate_baseline(d,{'A0':{}})
    def test_common(self):
        a=self.fixture();b=self.fixture();a['details']=[dict(code='1',profile='A0',signal='二买',horizons={'20':{'net':2}}),dict(code='2',profile='A0',signal='二买',horizons={'20':{'net':99}})];b['details']=[]
        rows=compare(a,b,{'1'},lambda x:dict(n=len(x),mean=sum(x)/len(x) if x else None));self.assertEqual(rows[2]['base_mean'],2);self.assertIsNone(rows[2]['test_mean'])
    def test_dates(self):self.assertLess(PERIODS['early'],PERIODS['middle']);self.assertLess(PERIODS['middle'],'2026-06-01')
if __name__=='__main__':unittest.main()
