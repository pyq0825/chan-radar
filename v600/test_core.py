import unittest
from .main import eligible,candidates
class Tests(unittest.TestCase):
 def test_markets(self):
  self.assertFalse(eligible('sh.688001','ABC'));self.assertTrue(eligible('sh.688001','ABC',True));self.assertTrue(eligible('sz.300001','ABC'));self.assertFalse(eligible('sh.600001','*ST ABC'))
 def test_short(self):self.assertEqual(candidates([]),[])
 def test_flat(self):
  from datetime import date,timedelta
  rows=[dict(day=str(date(2025,1,1)+timedelta(days=i)),high=10,low=9,close=9.5) for i in range(150)]
  self.assertEqual(candidates(rows),[])
