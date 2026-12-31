import unittest,tempfile,struct
from pathlib import Path
from market_v500_fix2 import convert_lc5
class Tests(unittest.TestCase):
 def test_convert(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.lc5';date=(2026-2004)*2048+1225;p.write_bytes(b''.join(struct.pack('<HHfffffII',date,m,100,102,99,101,0,0,0) for m in (575,580,585,590,595)));r=convert_lc5(p);self.assertEqual(len(r),1);self.assertEqual(r[0]['time'],'2026-12-25 09:45');self.assertEqual(r[0]['high'],102)
 def test_bad_file(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.lc5';p.write_bytes(b'x');self.assertRaises(ValueError,convert_lc5,p)
 def test_lunch(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.lc5';date=(2026-2004)*2048+1225;p.write_bytes(b''.join(struct.pack('<HHfffffII',date,m,100,102,99,101,0,0,0) for m in (680,685,690,785,790,795)));self.assertEqual([r['time'][-5:] for r in convert_lc5(p)],['11:30','13:15'])
