"""Isolated per-stock evaluation; reuse V2.9.5 research rules and checkpoints."""
import os,sys,time,subprocess,signal,json,hashlib,csv
from pathlib import Path

HERE=Path(__file__).resolve().parent

def supervise(cmd,timeout,label,heartbeat=30):
    start=time.monotonic(); deadline=start+timeout
    p=subprocess.Popen(cmd,start_new_session=True)
    try:
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError(f'{label}: timeout {timeout}s')
            try:
                rc=p.wait(timeout=min(heartbeat,remaining))
                if rc:raise RuntimeError(f'{label}: worker exit {rc}')
                return
            except subprocess.TimeoutExpired:
                print(f'HEARTBEAT {label} elapsed={time.monotonic()-start:.0f}s',flush=True)
    finally:
        if p.poll() is None:
            os.killpg(p.pid,signal.SIGKILL);p.wait()

def worker(kind,jobpath):
    import research_v294 as v
    import research_v20 as v20
    from datetime import date,timedelta
    j=v.load(Path(jobpath));out=Path(j['output']);b=v20.b;bs=b.r.bs
    print('STAGE',kind,j.get('code','calendar'),'login',flush=True)
    lg=bs.login()
    if lg.error_code!='0':raise RuntimeError(lg.error_msg)
    try:
        if kind=='calendar':
            end=date.fromisoformat(j['end']);q=bs.query_trade_dates(start_date=str(end-timedelta(days=900)),end_date=str(end));dates=[]
            while q.next():
                a=q.get_row_data()
                if a[1]=='1':dates.append(a[0])
            if q.error_code!='0' or len(dates)<160 or dates[-1]!=j['end']:raise ValueError('Invalid calendar')
            v.save(out,dates);return
        if kind=='fetch':
            code=j['code'];freq=j['freq'];symbol=('sh.' if code.startswith('6') else 'sz.')+code
            print('STAGE',code,'fetch',freq,flush=True)
            frame=b.fetch(symbol,freq,j['start'],j['end'])
            if frame.empty:raise ValueError('Empty history')
            tmp=out.with_suffix('.tmp');frame.to_pickle(tmp);tmp.replace(out);return
    finally:bs.logout()

def calculate(jobpath):
    import pandas as pd
    import research_v294 as v
    import research_v20 as v20
    import research_v22 as r22
    import research_v23 as r23
    import research_v292 as r292
    import research_v293 as r293
    import engine_v20 as engine
    from engine_v29 import simulate
    from research_v29 import bars
    from engine_v291 import diagnose
    from research_v293_fast import shared_structures
    j=v.load(Path(jobpath));code=j['code'];dates=j['dates'];params=j['params'];d=pd.read_pickle(j['daily']);m=pd.read_pickle(j['minute']);syn=v20.b.aggregate(m)
    if syn.empty or str(syn.date.iloc[-1].date())!=dates[-1] or str(d.date.iloc[-1].date())!=dates[-1]:raise ValueError('Stale history')
    print('STAGE',code,'structure_and_prefix_audit',flush=True)
    r292.update=r293.freeze_counter(r292.update)
    with shared_structures(engine) as info:
        x=r292.evaluate_compatible(r23.evaluate,r22,params,d,m,120,dates);print('CACHE',code,info(),flush=True)
    print('STAGE',code,'returns',flush=True)
    db=bars(d,'date');out={}
    for k,pf in params.items():
        tracks=x['variants'][k]['tracks'];audit=x['prefix_audit'][k];z=diagnose(tracks);tr=[]
        for t in tracks:
            if audit and t.get('confirm_time'):
                if not 0<t['bars']<=pf['limit']:raise ValueError('Confirmation window violated')
                a=simulate(db,dates,t);tr.append(dict(signal=t['signal'],confirm=t['confirm_time'],cost=100*(t['confirm_price']/t['origin']-1),bars=t['bars'],horizons=a['horizons']))
        out[k]=dict(audit=bool(audit),candidates=z['candidates'],waiting=z['waiting'],trades=tr)
    v.save(Path(j['output']),{'profiles':out})

def main():
    import research_v294 as v
    import research_v295 as old
    from engine_v292 import profiles
    site=HERE/'site';base=v.load(site/old.BASELINE);params=v.profiles(profiles('structure'));pool=old.validate_baseline(base,params)
    period=os.getenv('VALIDATION_PERIOD','middle');end=old.PERIODS[period];batch=int(os.getenv('BATCH_SIZE','25'));limit=int(os.getenv('STOCK_TIMEOUT','180'))
    if not 1<=batch<=100 or not 60<=limit<=900:raise ValueError('Invalid limits')
    # Original V2.9.5 fingerprint excludes the two new Fix1 modules.
    h=hashlib.sha256()
    for p in sorted(HERE.glob('*.py')):
        if p.name in ('research_v295_fix1.py','test_v295_fix1.py'):continue
        h.update(p.name.encode()+p.read_bytes())
    root=HERE/'.cache_v295'/h.hexdigest()[:16]/end/'120';root.mkdir(parents=True,exist_ok=True)
    def call(kind,data,timeout,label):
        job=root/'fix1_job.json';v.save(job,data);supervise([sys.executable,'-u',str(HERE/'research_v295_fix1.py'),kind,str(job)],timeout,label)
    cal=root/'fix1_calendar.json';call('calendar',dict(end=end,output=str(cal)),60,'calendar');dates=v.load(cal);start=dates[max(0,len(dates)-380)]
    records={c:v.load(root/(c+'.json')) for c in pool if (root/(c+'.json')).exists()}
    print(f'RESUME {len(records)}/100',flush=True)
    retry=os.getenv('RETRY_ERRORS')=='true';todo=[c for c in pool if c not in records or (retry and 'error' in records[c])][:batch];beg=time.monotonic()
    for i,code in enumerate(todo,1):
        print('START',code,flush=True);dest=root/(code+'.json')
        try:
            paths={}
            for freq in ('d','30'):
                p=root/(code+'_'+freq+'.pkl');paths[freq]=str(p)
                if p.exists():continue
                for attempt in range(3):
                    try:
                        call('fetch',dict(code=code,freq=freq,start=start,end=end,output=str(p)),60,code+' fetch '+freq);break
                    except (TimeoutError,RuntimeError) as e:
                        print('FETCH_RETRY',code,freq,attempt+1,str(e),flush=True)
                        p.unlink(missing_ok=True)
                        if attempt==2:raise
                        time.sleep(2)
            call('calculate',dict(code=code,dates=dates,params=params,daily=paths['d'],minute=paths['30'],output=str(dest)),limit,code+' calculate')
            rec=v.load(dest)
            if set(rec.get('profiles',{}))!=set(params):raise ValueError('Worker result incomplete')
        except Exception as e:
            rec={'error':str(e)};v.save(dest,rec);print('SKIP',code,str(e),flush=True)
            for freq in ('d','30'):(root/(code+'_'+freq+'.pkl')).unlink(missing_ok=True)
        records[code]=rec;elapsed=time.monotonic()-beg;print(f'PROGRESS {len(records)}/100 batch {i}/{len(todo)} elapsed={elapsed:.0f}s ETA={elapsed/i*(len(todo)-i):.0f}s',flush=True)
    result=v.report(records,pool,pool[:50],params,end,120)
    if not result['success']:raise RuntimeError('No successful stocks')
    common={c for c,r in records.items() if 'profiles' in r}-{e['code'] for e in base['errors']}
    result.update(comparison=old.compare(base,result,common,v.stats),common_codes=sorted(common),period=period,baseline_date=base['date'])
    v.save(site/f'research_v295_{period}.json',result)
    with (site/f'research_v295_{period}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(result['comparison'][0]));w.writeheader();w.writerows(result['comparison'])

if __name__=='__main__':
    if len(sys.argv)==1:main()
    elif sys.argv[1]=='calculate':calculate(sys.argv[2])
    else:worker(sys.argv[1],sys.argv[2])
