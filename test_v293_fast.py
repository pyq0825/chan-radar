import sys, types, unittest
import pandas as pd
from research_v293_fast import shared_structures
class TestCache(unittest.TestCase):
    def test_exact_prefix_and_copy(self):
        calls=[]
        engine=types.ModuleType('engine_v_mock')
        def structures(d):
            calls.append(len(d)); return [list(d.x)]
        engine.structures=structures
        other=types.ModuleType('research_v_mock'); other.structures=structures
        sys.modules[engine.__name__]=engine; sys.modules[other.__name__]=other
        try:
            d=pd.DataFrame({'x':[1,2,3]})
            with shared_structures(engine) as info:
                engine.structures(d)[0].append(9)
                self.assertEqual(other.structures(d),[[1,2,3]])
                self.assertEqual(engine.structures(d.iloc[:2]),[[1,2]])
                self.assertEqual(info().hits,1)
            self.assertIs(other.structures,structures)
            self.assertEqual(calls,[3,2])
        finally:
            del sys.modules[engine.__name__]; del sys.modules[other.__name__]
