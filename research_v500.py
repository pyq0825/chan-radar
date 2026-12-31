import csv,json,subprocess,sys,hashlib
from pathlib import Path
from statistics import mean
from backtest_v350 import evaluate,HORIZONS
from chan_core_v330 import Bar,analyze
from research_v430 import study as historical_study
from research_v420 import ASOF,INDICES,analyze_rows,write,candidates
from interface_v410 import read_bars,daily_signals,read_csv,compare_exports
ROOT=Path(__file__).resolve().parent
END=ASOF.date().isoformat()
def study(bars,events,covered):
    cohorts={'all':events,'daily_only':[e for e in events if e['frames']==['D']], 'daily_intraday':[e for e in events if e['classification']=='daily_intraday'],'intraday_multi':[e for e in events if e['classification']=='intraday_multi'],'minute_single':[e for e in events if e['classification']=='single_frame' and 'D' not in e['frames']], 'daily_covered':[e for e in events if 'D' in e['frames'] and e['time'][:10] in covered]}
    out=[];days={b['day'] for b in bars}
    for name,items in cohorts.items():
        for h in HORIZONS:
            for period in ('all','2024','2025','2026'):
                use=[e for e in items if period=='all' or e['time'].startswith(period)];valid=[dict(day=e['time'][:10],side='B') for e in use if e['time'][:10] in days]
                r=evaluate(bars,valid,h);tr=r['trades'];non=[]
                for t in sorted(tr,key=lambda t:t['entry']):
                    if not non or t['entry']>non[-1]['exit']:non.append(t)
                vals=[t['net'] for t in non];out.append(dict(cohort=name,horizon=h,period=period,missing_calendar=len(use)-len(valid),independent_n=len(vals),independent_mean=mean(vals) if vals else None,without_best=mean(sorted(vals)[:-1]) if len(vals)>1 else None,**r))
    return out

def fetch_minute(code,path):
    import akshare as ak
    errors=[]
    for name in ('index_zh_hist_min_em','index_zh_a_hist_min_em','index_zh_a_hist_min'):
        try:
            fn=getattr(ak,name);df=fn(symbol=code.split('.')[0],period='15',start_date='2024-01-01 09:30:00',end_date=END+' 15:00:00');cols=dict(zip(('time','open','high','low','close'),('\u65f6\u95f4','\u5f00\u76d8','\u6700\u9ad8','\u6700\u4f4e','\u6536\u76d8')));rows=[{k:str(r[v])[:16] if k=='time' else float(r[v]) for k,v in cols.items()} for _,r in df.iterrows()];write(path,rows)
            if read_bars(path,ASOF):return
            raise ValueError('empty within cutoff')
        except Exception as e:errors.append(name+': '+repr(e))
    raise RuntimeError('; '.join(errors))
def chart(bars):
    result=analyze([Bar(b['day'],b['high'],b['low']) for b in bars],closes=[(b['day'],b['close']) for b in bars]);return dict(bars=bars,levels=result['levels'])
def worker(code):
    import v330_market as market
    from interface_v410 import aggregate
    cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);daily,status=market.load_index(code,cache)
    bars=[] if daily is None else [dict(day=str(t.date()),open=float(r.open),high=float(r.high),low=float(r.low),close=float(r.close)) for t,r in daily.iterrows() if str(t.date())<=END]
    archive=json.loads((ROOT/'site/research_v380.json').read_text(encoding='utf8'));old=daily_signals(archive.get(code,{}).get('events',[]));old=[e for e in old if e['time'][:10]<=END]
    rows=[];diagnostic=[];source='missing';p=ROOT/'data/v500_cache'/f'{code}.csv'
    for f in (ROOT/'data/v410_intraday'/f'{code}.csv',p,ROOT/'data/v430_cache'/f'{code}.csv',ROOT/'data/v420_cache'/f'{code}.csv'):
        if f.exists():
            try:
                rows=read_bars(f,ASOF)
                if rows:source=str(f.relative_to(ROOT));break
            except Exception as e:diagnostic.append(str(e))
    if not rows:
        try:
            subprocess.run([sys.executable,__file__,'fetch',code,str(p)],timeout=80,check=True,capture_output=True,text=True);rows=read_bars(p,ASOF);source='akshare'
        except Exception as e:diagnostic.append((getattr(e,'stderr',None) or str(e))[-1500:])
    complete,_=aggregate(rows,15);covered={r['time'][:10] for r in complete};res=analyze_rows(rows,old);events=res['candidates'];return dict(daily_status=status,minute_source=source,diagnostic=diagnostic,covered_days=len(covered),coverage=res['coverage'],summary=study(bars,events,covered),candidate_count=len(events),daily_bars=len(bars),candidates=events,chart=chart(bars),regime=market.regime(daily,END,daily.index) if daily is not None else 'unknown')
def main():
    out={};site=ROOT/'site'
    for code in INDICES:
        try:
            r=subprocess.run([sys.executable,__file__,'worker',code],timeout=300,check=True,capture_output=True,text=True);out[code]=json.loads(r.stdout.splitlines()[-1])
        except Exception as e:out[code]=dict(error=(getattr(e,'stderr',None) or str(e))[-1800:],summary=[])
    try:comparison=compare_exports(*(read_csv(ROOT/'data'/f'v410_{k}.csv') for k in ('official','shadow','coverage')))
    except Exception as e:comparison=dict(status='invalid_exports',error=str(e))
    gate=site/'research_v400.json';result=dict(mode='historical_index_research_only',decision='DO_NOT_PROMOTE',production='V2.8.1_UNCHANGED',asof=END,indices=out,comparison=comparison,future_status='V5.0 prospective validation not established',prior_gate_available=gate.exists())
    (site/'research_v500.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    with (site/'research_v500.csv').open('w',encoding='utf-8-sig',newline='') as f:
        fields=['code','cohort','horizon','period','n','pending','missing_calendar','mean','win','pf','worst_dd','independent_n','independent_mean','without_best'];w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
        for code,a in out.items():
            for r in a['summary']:w.writerow(dict(code=code,**r))
if __name__=='__main__':
    if len(sys.argv)==1:main()
    elif sys.argv[2] in INDICES:
        if sys.argv[1]=='fetch':fetch_minute(sys.argv[2],Path(sys.argv[3]))
        elif sys.argv[1]=='worker':print(json.dumps(worker(sys.argv[2]),allow_nan=False))
