import os,sys,csv,json,hashlib
from pathlib import Path
from collections import Counter
from statistics import mean
PICKS=('A0','A02','A03','A04','C03','C06')
PERIODS={'baseline':'research_v294_100_2026-12-25_120.json','middle':'research_v295_middle.json','early':'research_v295_early.json'}
HERE=Path(__file__).resolve().parent

def common_pool(data):
    b=data['baseline'];pool=b['pool']
    for d in data.values():
        if d['pool']!=pool or len(pool)!=100 or d['processed']!=100 or d['params']!=b['params'] or d['days']!=120:raise ValueError('Incomplete or incompatible prior research')
    return set(pool)-{e['code'] for d in data.values() for e in d['errors']}

def signature(t):return (t['signal'],str(t['confirm']),round(float(t['cost']),6),int(t['bars']))

def summarize(events,strategies,stats):
    mature=[e for e in events if all(e['exits'].get(k) is not None for k in strategies)];rows=[]
    for k in strategies:
        closed=[e['exits'][k] for e in events if e['exits'].get(k) is not None];v=[e['exits'][k] for e in mature];nets=[x['net'] for x in v];s=stats(nets)
        avg=lambda f:mean([x[f] for x in v if x.get(f) is not None]) if any(x.get(f) is not None for x in v) else None
        rows.append(dict(strategy=k,total=len(events),closed=len(closed),common=len(v),trigger=sum(x['reason']!='time_cap' for x in closed),cap=sum(x['reason']=='time_cap' for x in closed),without_best=mean(sorted(nets)[:-1]) if len(nets)>1 else None,**s,**{f:avg(f) for f in ('mdd','mfe','mae','giveback','days','after5')}))
    return rows

def worker(path):
    import pandas as pd
    import research_v294 as v
    import research_v22 as r22
    import research_v23 as r23
    import research_v292 as r292
    import research_v293 as r293
    import research_v20 as v20
    import engine_v20 as engine
    from research_v293_fast import shared_structures
    from research_v29 import bars
    from engine_v291 import experiment
    from engine_v28 import analyze
    from radar_v281 import joint
    j=v.load(Path(path));dates=j['dates'];params=j['params'];d=pd.read_pickle(j['daily']);m=pd.read_pickle(j['minute']);syn=v20.b.aggregate(m)
    if syn.empty or str(syn.date.iloc[-1].date())!=dates[-1] or str(d.date.iloc[-1].date())!=dates[-1]:raise ValueError('Stale history')
    r292.update=r293.freeze_counter(r292.update)
    with shared_structures(engine):x=r292.evaluate_compatible(r23.evaluate,r22,params,d,m,120,dates)
    tracks=[]
    for k in params:
        expected=[t for t in j['expected'] if t['profile']==k]
        actual=[t for t in x['variants'][k]['tracks'] if t.get('confirm_time')] if x['prefix_audit'][k] else []
        def sig(t):return signature(dict(signal=t['signal'],confirm=t['confirm_time'],cost=100*(t['confirm_price']/t['origin']-1),bars=t['bars']))
        if Counter(map(sig,actual))!=Counter(map(signature,expected)):raise ValueError('Prior confirmation mismatch '+k)
        tracks.extend((k,t) for t in actual)
    db=bars(d,'date');mb=bars(m,'time');needed=set()
    for k,t in tracks:
        i=dates.index(str(t['confirm_time'])[:10]);needed.update(dates[i+1:i+21])
    # Reconstruct sell evidence on each daily prefix, never from a later snapshot.
    de=[];je=[]
    for day in sorted(needed):
        a=analyze([b for b in db if b[0][:10]<=day])['events'];b=analyze([z for z in mb if z[0][:10]<=day])['events']
        de.extend(e for e in a if e['status']=='confirmed' and str(e['resolution'])[:10]==day)
        je.extend(e for e in joint(a,b) if str(e['available'])[:10]==day)
    events=[dict(code=j['code'],profile=k,signal=t['signal'],confirm=t['confirm_time'],invalid=t['invalid'],exits=experiment(db,dates,t,de,je)) for k,t in tracks]
    v.save(Path(j['output']),dict(events=events))

def main():
    import research_v294 as v
    from research_v295_fix1 import supervise
    from engine_v291 import ALL
    data={k:v.load(HERE/'site'/f) for k,f in PERIODS.items()};common=common_pool(data);period=os.getenv('PERIOD','middle');src=data[period];end=src['date'];params={k:src['params'][k] for k in PICKS};batch=int(os.getenv('BATCH_SIZE','10'));limit=int(os.getenv('STOCK_TIMEOUT','300'))
    if not 1<=batch<=100 or not 60<=limit<=900:raise ValueError('Invalid limits')
    # Fingerprint includes all prior results and Python implementations.
    h=hashlib.sha256()
    for p in sorted(HERE.glob('*.py')):h.update(p.name.encode()+p.read_bytes())
    for k in PERIODS:h.update(json.dumps(data[k],sort_keys=True).encode())
    root=HERE/'.cache_v296'/h.hexdigest()[:16]/period;root.mkdir(parents=True,exist_ok=True)
    expected={c:[t for t in src['details'] if t['code']==c and t['profile'] in PICKS] for c in sorted(common)};expected={c:t for c,t in expected.items() if t}
    def call(script,kind,j,timeout,label):
        p=root/'job.json';v.save(p,j);supervise([sys.executable,'-u',str(HERE/script),kind,str(p)],timeout,label)
    cal=root/'calendar.json';call('research_v295_fix1.py','calendar',dict(end=end,output=str(cal)),60,'calendar');dates=v.load(cal);start=dates[max(0,len(dates)-380)]
    records={c:v.load(root/(c+'.json')) for c in expected if (root/(c+'.json')).exists()};retry=os.getenv('RETRY_ERRORS')=='true'
    for c in [c for c in expected if c not in records or (retry and 'error' in records[c])][:batch]:
        print('START',period,c,flush=True);dest=root/(c+'.json')
        try:
            paths={}
            for freq in ('d','30'):
                p=root/(c+'_'+freq+'.pkl');paths[freq]=str(p)
                if p.exists():continue
                for attempt in range(3):
                    try:call('research_v295_fix1.py','fetch',dict(code=c,freq=freq,start=start,end=end,output=str(p)),60,c+' '+freq);break
                    except (RuntimeError,TimeoutError):
                        p.unlink(missing_ok=True)
                        if attempt==2:raise
            call('research_v296.py','worker',dict(code=c,dates=dates,params=params,expected=expected[c],daily=paths['d'],minute=paths['30'],output=str(dest)),limit,c+' calculate');rec=v.load(dest)
            if 'events' not in rec:raise ValueError('Incomplete worker output')
        except Exception as e:rec={'error':str(e)};v.save(dest,rec)
        records[c]=rec;print('PROGRESS',len(records),'/',len(expected),flush=True)
    events=[e for r in records.values() for e in r.get('events',[])];rows=[]
    for k in PICKS:
        for sig in ('all','二买','三买'):
            rows.extend(dict(profile=k,signal=sig,**r) for r in summarize([e for e in events if e['profile']==k and (sig=='all' or e['signal']==sig)],ALL,v.stats))
    groups={}
    for e in events:groups.setdefault((e['code'],e['signal'],e['confirm'][:10]),set()).add(e['profile'])
    result=dict(period=period,date=end,common_codes=sorted(common),target=len(expected),processed=len(records),success=sum('events' in r for r in records.values()),errors=[dict(code=c,error=r['error']) for c,r in records.items() if 'error' in r],rows=rows,events=events,duplicates=[dict(code=c,signal=s,date=d,profiles=sorted(p)) for (c,s,d),p in groups.items() if len(p)>1]);site=HERE/'site';v.save(site/f'research_v296_{period}.json',result)
    with (site/f'research_v296_{period}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':
    if len(sys.argv)>1:worker(sys.argv[2])
    else:main()
