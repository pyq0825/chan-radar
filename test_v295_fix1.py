import unittest,sys,time
from research_v295_fix1 import supervise
class T(unittest.TestCase):
    def test_success(self):supervise([sys.executable,'-c','pass'],3,'success',.1)
    def test_timeout(self):
        t=time.monotonic()
        with self.assertRaises(TimeoutError):supervise([sys.executable,'-c','import time;time.sleep(30)'],.3,'blocked',.1)
        self.assertLess(time.monotonic()-t,3)
        supervise([sys.executable,'-c','pass'],3,'next',.1)
    def test_failure(self):
        with self.assertRaises(RuntimeError):supervise([sys.executable,'-c','raise SystemExit(2)'],3,'failure',.1)
if __name__=='__main__':unittest.main()
