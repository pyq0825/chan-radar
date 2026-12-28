import os,json,hashlib,time,statistics,csv,random,math
from pathlib import Path
from collections import defaultdict

ROOT=Path('.cache_v294')

def profiles(base):
    specs=[('A0','A',5,40,False),('A02','A',5,24,False),('A03','A',3,40,False),('A04','A',3,24,False),('A05','A',5,120,False),('B0','B',5,40,False),('B02','B',5,120,False),('C0','C',5,40,False),('C02','C',5,120,False),('C03','C',5,40,True),('C04','C',5,80,True),('C05','C',5,120,True),('C06','C',3,80,True),('C07','C',3,120,True)]
    return {k:dict(base[m+'0'],cost=c,limit=n,zone_overlap=z) for k,m,c,n,z in specs}

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8');tmp.replace(path)

def load(path):return json.loads(path.read_text(encoding='utf-8'))

def sample(original,eligible,n):
    extras=sorted(set(eligible)-set(original));random.Random(294).shuffle(extras)
    if len(original)!=50 or len(extras)<n-50:raise ValueError('Insufficient stock pool')
    return list(original)+extras[:n-50]

def stats(values):
    p=[x for x in values if x>0];l=[-x for x in values if x<0];n=len(values)
    return dict(n=n,mean=statistics.mean(values) if n else None,median=statistics.median(values) if n else None,win=100*len(p)/n if n else None,pf=sum(p)/sum(l) if l else None,payoff=statistics.mean(p)/statistics.mean(l) if p and l else None)

def report(records,pool,original,params,day,days):
    rows=[];details=[];duplicates=defaultdict(set)
    for code,r in records.items():
        for k,z in r.get('profiles',{}).items():
            for t in z['trades']:
                details.append(dict(code=code,profile=k,**t));duplicates[(code,t['signal'],t['confirm'][:10])].add(k)
    for scope,codes in [('all',set(pool)),('original',set(original)),('new',set(pool)-set(original))]:
        for k in params:
            zz=[r['profiles'][k] for c,r in records.items() if c in codes and 'profiles' in r]
            for signal in ('all','二买','三买'):
                tt=[t for t in details if t['code'] in codes and t['profile']==k and (signal=='all' or t['signal']==signal)]
                for n in (5,10,20):
                    h=[t['horizons'][str(n)] for t in tt if str(n) in t['horizons']]
                    rows.append(dict(scope=scope,profile=k,signal=signal,horizon=n,confirmed=len(tt),audit_fail=sum(not z['audit'] for z in zz),candidates=sum(z['candidates'] for z in zz) if signal=='all' else None,waiting=sum(z['waiting'] for z in zz) if signal=='all' else None,mae=statistics.mean(x['mae'] for x in h) if h else None,**stats([x['net'] for x in h])))
    return dict(date=day,days=days,pool=pool,params=params,processed=len(records),success=sum('profiles' in r for r in records.values()),errors=[dict(code=c,error=r['error']) for c,r in records.items() if 'error' in r],rows=rows,details=details,duplicates=[dict(code=c,signal=s,date=d,profiles=sorted(p)) for (c,s,d),p in duplicates.items() if len(p)>1])

def main():
    import pandas as pd
    import research_v20 as v20
    import research_v22 as r22
    import research_v23 as r23
    import research_v292 as r292
    import research_v293 as r293
    import engine_v20 as engine
    from engine_v292 import profiles as base
    from engine_v29 import simulate
    from research_v29 import bars
    from engine_v291 import diagnose
    from research_v293_fast import shared_structures
    from datetime import date,timedelta
    n=int(os.getenv('POOL_SIZE','100'));days=int(os.getenv('REPLAY_DAYS','120'));batch=int(os.getenv('BATCH_SIZE','25'));cutoff=date.fromisoformat(os.getenv('REPLAY_END','2026-12-25'))
    if n not in (50,100,200,500) or days not in (60,120) or not 1<=batch<=100:raise ValueError('Invalid inputs')
    params=profiles(base('structure'));b=v20.b;bs=b.r.bs
    fingerprint=hashlib.sha256()
    for p in sorted(Path('.').glob('*.py')):fingerprint.update(p.name.encode()+p.read_bytes())
    key=fingerprint.hexdigest()[:16];root=ROOT/key/str(cutoff)/str(days);root.mkdir(parents=True,exist_ok=True)
    lg=bs.login()
    if lg.error_code!='0':raise RuntimeError(lg.error_msg)
    prior=r292.update;r292.update=r293.freeze_counter(prior)
    try:
        cal=bs.query_trade_dates(start_date=str(cutoff-timedelta(days=900)),end_date=str(cutoff));dates=[]
        while cal.next():
            a=cal.get_row_data()
            if a[1]=='1':dates.append(a[0])
        if cal.error_code!='0' or len(dates)<days+40:raise RuntimeError('Calendar unavailable')
        end=dates[-1];start=dates[max(0,len(dates)-days-260)]
        manifest=root/'universe.json'
        if manifest.exists():eligible=load(manifest)
        else:
            q=bs.query_all_stock(day=end);eligible=[]
            while q.next():
                a=dict(zip(q.fields,q.get_row_data()));code=a['code'].split('.')[-1];name=a.get('code_name','')
                if code.startswith(('600','601','603','605','000','001','002','003','300','301')) and a.get('tradeStatus')=='1' and 'ST' not in name.upper() and '退' not in name:eligible.append(code)
            if q.error_code!='0' or len(eligible)<500:raise RuntimeError('Universe unavailable')
            save(manifest,eligible)
        pool=sample(r23.HOLDOUT,eligible,n);records={}
        for code in pool:
            p=root/(code+'.json')
            if p.exists():records[code]=load(p)
        todo=[c for c in pool if c not in records or (os.getenv('RETRY_ERRORS')=='true' and 'error' in records[c])][:batch];started=time.monotonic()
        for i,code in enumerate(todo,1):
            try:
                symbol=('sh.' if code.startswith('6') else 'sz.')+code
                def fetch(freq):
                    path=root/(code+'_'+freq+'.pkl')
                    if path.exists():return pd.read_pickle(path)
                    frame=b.fetch(symbol,freq,start,end)
                    if frame.empty:raise ValueError('Empty history')
                    tmp=path.with_suffix('.tmp');frame.to_pickle(tmp);tmp.replace(path);return frame
                d=fetch('d');m=fetch('30');syn=b.aggregate(m)
                if syn.empty or str(syn.date.iloc[-1].date())!=end or str(d.date.iloc[-1].date())!=end:raise ValueError('Stale history')
                with shared_structures(engine) as info:
                    x=r292.evaluate_compatible(r23.evaluate,r22,params,d,m,days,dates);print('CACHE',code,info(),flush=True)
                db=bars(d,'date');out={}
                for k,pf in params.items():
                    tracks=x['variants'][k]['tracks'];audit=x['prefix_audit'][k];z=diagnose(tracks);tr=[]
                    for t in tracks:
                        if audit and t.get('confirm_time'):
                            if not 0<t['bars']<=pf['limit']:raise ValueError('Confirmation window violated')
                            a=simulate(db,dates,t);tr.append(dict(signal=t['signal'],confirm=t['confirm_time'],cost=100*(t['confirm_price']/t['origin']-1),bars=t['bars'],horizons=a['horizons']))
                    out[k]=dict(audit=bool(audit),candidates=z['candidates'],waiting=z['waiting'],trades=tr)
                rec={'profiles':out}
            except Exception as e:
                rec={'error':str(e)};print('ERROR',code,e,flush=True)
                for freq in ('d','30'):(root/(code+'_'+freq+'.pkl')).unlink(missing_ok=True)
            save(root/(code+'.json'),rec);records[code]=rec
            elapsed=time.monotonic()-started;print(f'PROGRESS {len(records)}/{n} batch {i}/{len(todo)} elapsed={elapsed:.0f}s batch_ETA={elapsed/i*(len(todo)-i):.0f}s',flush=True)
        result=report(records,pool,r23.HOLDOUT,params,end,days)
        if not result['success']:raise RuntimeError('No successful stocks; no publication')
        site=Path('site');stem=f'research_v294_{n}_{cutoff}_{days}'
        save(site/(stem+'.json'),result);save(site/'research_v294.json',result)
        with (site/'research_v294.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(result['rows'][0]));w.writeheader();w.writerows(result['rows'])
    finally:r292.update=prior;bs.logout()

if __name__=='__main__':main()
