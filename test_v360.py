import unittest
from stability_v360 import analyze_index,period_trades,metrics,nonoverlap

def t(day,entry,exit,gross=2):return dict(day=day,entry=entry,exit=exit,gross=gross,side='B')
def row(trades,name='new_all'):return dict(cohort=name,side='B',horizon=5,trades=trades,n=len(trades),pending=0)
class Tests(unittest.TestCase):
 def test_purge(self):
  a=t('2024-12-29','2024-12-30','2025-01-06');self.assertEqual(period_trades([a],'train'),([],1));self.assertEqual(period_trades([a],'validation'),([],0))
 def test_cost(self):self.assertAlmostEqual(metrics([t('a','b','c')],.5)['mean'],1.5)
 def test_overlap(self):
  a=t('01','02','08');b=t('03','04','09');c=t('07','08','12');self.assertEqual(nonoverlap([a,b,c]),[a,c])
 def test_insufficient(self):self.assertEqual(analyze_index([row([t('2024-01-01','2024-01-02','2024-01-10')])])['decisions'][0]['status'],'insufficient_training_evidence')
 def test_training_only(self):
  from datetime import date,timedelta
  def sample(year,g):
   out=[]
   for i in range(10):
    d=date(year,1,1)+timedelta(days=i*10);out.append(t(str(d),str(d+timedelta(days=1)),str(d+timedelta(days=6)),g))
   return out
  a=row(sample(2024,3)+sample(2025,2)+sample(2026,-2),'A');b=row(sample(2024,2)+sample(2025,2)+sample(2026,20),'B');r=analyze_index([a,b])['decisions'][0];self.assertEqual(r['selected']['cohort'],'A');self.assertEqual(r['status'],'holdout_not_passed')
 def test_invalid(self):
  with self.assertRaises(ValueError):period_trades([t('2024-01-02','2024-01-01','2024-01-08')],'train')
