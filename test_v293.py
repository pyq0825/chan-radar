import unittest
from research_v293 import freeze_counter,validate
class Test(unittest.TestCase):
    def test_counter(self):
        def original(t,g,p,seed=False):
            if not seed:t['bars']+=1
            if g=='confirm':t['confirm_time']='x'
            if g=='invalid':t['status']='invalid'
        u=freeze_counter(original);t={'bars':7,'status':'waiting'};p={'limit':40};u(t,'confirm',p)
        self.assertEqual(t['bars'],8)
        for _ in range(300):u(t,'later',p)
        u(t,'invalid',p);self.assertEqual(t['bars'],8);self.assertEqual(t['status'],'invalid');self.assertEqual(t['confirm_bars'],8)
    def test_guard(self):
        def original(t,g,p,seed=False):t.update(bars=41,confirm_time='x')
        with self.assertRaises(ValueError):freeze_counter(original)({'bars':40},None,{'limit':40})
    def test_result(self):
        d={'success':46,'params':{'A0':{'limit':40}},'details':[{'profile':'A0','bars':8}],'rows':[{'limit':40,'avg_bars':8}]};validate(d)
        d['details'][0]['bars']=228
        with self.assertRaises(ValueError):validate(d)
if __name__=='__main__':unittest.main()
