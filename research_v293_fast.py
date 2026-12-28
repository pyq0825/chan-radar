import copy
import functools
import pickle
import sys
import time
from contextlib import contextmanager

@contextmanager
def shared_structures(engine, limit=2048):
    original = engine.structures
    @functools.lru_cache(maxsize=limit)
    def cached(payload):
        args, kwargs = pickle.loads(payload)
        return original(*args, **kwargs)
    def wrapper(*args, **kwargs):
        try:
            key = pickle.dumps((args, kwargs), protocol=5)
        except (TypeError, pickle.PicklingError):
            return original(*args, **kwargs)
        return copy.deepcopy(cached(key))
    patched = []
    for name, module in list(sys.modules.items()):
        if module is not None and (module is engine or name.startswith(('engine_v','research_v'))):
            for attr, value in list(vars(module).items()):
                if value is original:
                    patched.append((module, attr))
                    setattr(module, attr, wrapper)
    try:
        yield cached.cache_info
    finally:
        for module, attr in patched:
            setattr(module, attr, original)
        cached.cache_clear()

def main():
    import os
    import engine_v20 as engine
    import research_v292 as r292
    import research_v293 as r293
    original = r292.evaluate_compatible
    mode = os.environ.get('FAST_MODE', 'verify')
    count = 0
    mismatch = False
    started = time.monotonic()
    def evaluate(*args, **kwargs):
        nonlocal count, mismatch
        t = time.monotonic()
        if mode == 'off':
            result = original(*args, **kwargs)
        else:
            with shared_structures(engine) as info:
                result = original(*args, **kwargs)
                print('FAST_CACHE', info(), flush=True)
            if mode == 'verify' and count == 0:
                expected = original(*args, **kwargs)
                if pickle.dumps(result, protocol=5) != pickle.dumps(expected, protocol=5):
                    mismatch = True
                    raise RuntimeError('Fast/reference mismatch; stop publication')
                print('FAST_REFERENCE_MATCH', flush=True)
        count += 1
        elapsed = time.monotonic()-started
        print(f'FAST_PROGRESS evaluations={count} seconds={time.monotonic()-t:.1f} elapsed={elapsed:.1f}', flush=True)
        return result
    r292.evaluate_compatible = evaluate
    try:
        r293.run()
    finally:
        r292.evaluate_compatible = original
    if mismatch or not count:
        raise RuntimeError('No successful evaluator calls')

if __name__ == '__main__':
    main()
