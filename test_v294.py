import unittest
from research_v294 import profiles,sample,stats,report
class Tests(unittest.TestCase):
    def test_profiles(self):
        p=profiles({x+'0':{'mode':x} for x in 'ABC'});self.assertEqual(len(p),14);self.assertEqual(p['A04']['cost'],3);self.assertTrue(p['C07']['zone_overlap']);self.assertEqual(p['C07']['limit'],120)
    def test_sample(self):
        a=list(map(str,range(50)));b=list(map(str,range(600)));self.assertEqual(sample(a,b,100),sample(a,b,500)[:100]);self.assertEqual(len(set(sample(a,b,500))),500)
    def test_stats(self):
        x=stats([2,-1,0]);self.assertEqual(x['median'],0);self.assertEqual(x['pf'],2);self.assertIsNone(stats([])['mean'])
    def test_report(self):
        r={'x':{'profiles':{'A0':{'audit':True,'candidates':1,'waiting':1,'trades':[{'signal':'二买','confirm':'2026-01-01','horizons':{'5':{'net':2,'mae':-1}}}]}}}}
        d=report(r,['x','y'],['x'],{'A0':{}},'2026-01-02',60);self.assertEqual(d['success'],1);self.assertEqual(d['rows'][0]['mean'],2);self.assertEqual(d['rows'][1]['n'],0)
if __name__=='__main__':unittest.main()
