import unittest
from research_v296 import common_pool,summarize,signature
class T(unittest.TestCase):
    def test_pool(self):
        p=list(map(str,range(100)));a=dict(pool=p,processed=100,params={},days=120,errors=[{'code':'0'}]);b=dict(a,errors=[{'code':'1'}]);self.assertEqual(len(common_pool({'baseline':a,'middle':b,'early':a})),98)
        with self.assertRaises(ValueError):common_pool({'baseline':a,'middle':dict(b,processed=50)})
    def test_mature(self):
        x={'net':3,'reason':'5d','days':5};y={'net':-1,'reason':'time_cap','days':20};r=summarize([{'exits':{'a':x,'b':y}},{'exits':{'a':x,'b':None}}],['a','b'],lambda n:{'n':len(n),'mean':sum(n)/len(n) if n else None});self.assertEqual(r[0]['closed'],2);self.assertEqual(r[0]['common'],1);self.assertEqual(r[1]['mean'],-1);self.assertIsNone(r[0]['without_best'])
    def test_sig(self):self.assertEqual(signature(dict(signal='x',confirm='d',cost=1.00000001,bars=4)),('x','d',1,4))
if __name__=='__main__':unittest.main()
