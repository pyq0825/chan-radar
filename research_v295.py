"""Frozen V2.9.4 profiles, earlier nonoverlapping historical periods."""
import os,json,csv,tempfile
from pathlib import Path
from contextlib import contextmanager

PERIODS={'early':'2025-11-28','middle':'2026-05-29'}
BASELINE='research_v294_100_2026-12-25_120.json'

def validate_baseline(d,params):
    if d['date']!='2026-12-25' or d['days']!=120 or len(d['pool'])!=100 or len(set(d['pool']))!=100 or d['processed']!=100:raise ValueError('Complete V2.9.4 100-stock baseline required')
    if d['params']!=params:raise ValueError('Frozen profile mismatch')
    if d['success']!=100-len(d['errors']):raise ValueError('Baseline coverage mismatch')
    return list(d['pool'])

def compare(base,test,common,stats):
    rows=[]
    for k in base['params']:
        for signal in ('all','二买','三买'):
            for horizon in (5,10,20):
                def values(d):
                    return [t['horizons'][str(horizon)]['net'] for t in d['details'] if t['code'] in common and t['profile']==k and (signal=='all' or t['signal']==signal) and str(horizon) in t['horizons']]
                a,b=stats(values(base)),stats(values(test))
                rows.append(dict(profile=k,signal=signal,horizon=horizon,common=len(common),**{'base_'+x:y for x,y in a.items()},**{'test_'+x:y for x,y in b.items()}))
    return rows

def run():
    import research_v294 as v
    from engine_v292 import profiles
    root=Path.cwd();site=root/'site';base=v.load(site/BASELINE);pool=validate_baseline(base,v.profiles(profiles('structure')))
    period=os.getenv('VALIDATION_PERIOD','middle');end=PERIODS[period];days=120
    original_sample,original_report,original_root=v.sample,v.report,v.ROOT
    env={k:os.environ.get(k) for k in ('POOL_SIZE','REPLAY_DAYS','REPLAY_END')}
    os.environ.update(POOL_SIZE='100',REPLAY_DAYS=str(days),REPLAY_END=end)
    captured={}
    def sample(original,eligible,n):
        if n!=100 or list(original)!=pool[:50]:raise ValueError('Pool mismatch')
        return pool.copy()
    def report(records,pool_arg,original,params,day,days):
        result=original_report(records,pool_arg,original,params,day,days)
        if day!=end or days!=120 or params!=base['params']:raise ValueError('Validation period/parameters mismatch')
        common={c for c,r in records.items() if 'profiles' in r}-{e['code'] for e in base['errors']}
        result['comparison']=compare(base,result,common,v.stats);result['common_codes']=sorted(common);result['period']=period;result['baseline_date']=base['date'];captured.update(result);return result
    try:
        v.sample=sample;v.report=report;v.ROOT=root/'.cache_v295'
        with tempfile.TemporaryDirectory(prefix='v295-') as temp:
            temp=Path(temp);(temp/'site').mkdir()
            for p in root.glob('*.py'):(temp/p.name).symlink_to(p)
            os.chdir(temp)
            try:v.main()
            finally:os.chdir(root)
        if not captured:raise RuntimeError('No validation result')
        v.save(site/f'research_v295_{period}.json',captured)
        with (site/f'research_v295_{period}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(captured['comparison'][0]));w.writeheader();w.writerows(captured['comparison'])
    finally:
        v.sample,v.report,v.ROOT=original_sample,original_report,original_root
        for k,val in env.items():
            if val is None:os.environ.pop(k,None)
            else:os.environ[k]=val
if __name__=='__main__':run()
