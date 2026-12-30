import unittest
from gate_v400 import historical,compare_exports,future_gate,POLICY,stats
class Tests(unittest.TestCase):
 def test_missing(self):self.assertEqual(historical([])['status'],'missing_policy_cohort')
 def test_small(self):
  t=dict(day='2024-01-01',entry='2024-01-02',exit='2024-01-09',gross=6.92);r=dict(cohort='filtered',side='B',horizon=5,trades=[t],n=1);self.assertEqual(historical([r])['status'],'historical_gate_not_passed')
 def test_compare(self):
  a=dict(code='000001',day='2027-01-04');b=dict(code='000002',day='2027-01-04');self.assertEqual(compare_exports([a],[b],[a,b])['counts'],dict(both=0,official_only=1,shadow_only=1,neither=0));self.assertEqual(compare_exports([a],[],[])['status'],'invalid_or_missing_coverage')
 def test_future(self):
  m=dict(policy=POLICY,freeze_id='a',frozen_on='2026-12-30');self.assertEqual(future_gate(None,m,'000001.SH')['status'],'waiting_for_future_observations')
  t=dict(code='000001.SH',freeze_id='a',cohort='filtered',side='B',horizon=5,day='2026-12-29')
  with self.assertRaises(ValueError):future_gate([t],m,'000001.SH')
 def test_overlap(self):
  a=dict(day='2024-01-01',entry='2024-01-02',exit='2024-01-10',gross=2);b=dict(a,day='2024-01-03',entry='2024-01-04');self.assertEqual(stats([a,b],2)['n'],1)
