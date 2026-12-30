import csv,json,sys,subprocess,hashlib,os
from pathlib import Path
from datetime import datetime
from interface_v410 import read_bars,aggregate,signals,daily_signals,integrate
from gate_v400 import INDICES
ROOT=Path(__file__).resolve().parent
ASOF=datetime(2026,12,25,15)
FIELDS=['time','open','high','low','close']
def write(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp')
    with tmp.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    read_bars(tmp,ASOF);tmp.replace(path)
def fetch(code,path):
    import akshare as ak
    df=ak.index_zh_a_hist_min_em(symbol=code.split('.')[0],period='15',start_date='2024-01-01 09:30:00',end_date='2026-12-25 15:00:00')
    # Provider columns: time, open, close, high, low (explicit Chinese names).
    cols=dict(zip(FIELDS,['\u65f6\u95f4','\u5f00\u76d8','\u6700\u9ad8','\u6700\u4f4e','\u6536\u76d8']))
    rows=[{k:(str(r[v])[:16] if k=='time' else float(r[v])) for k,v in cols.items()} for _,r in df.iterrows()]
    if not rows:raise ValueError('empty provider response')
    write(path,rows)
def candidates(events):
    return [e for e in events if e['side']=='B' and e['classification']!='conflict' and any(t in ('B2_candidate','B3_candidate') for x in e['evidence'] for t in x['types'])]
def analyze_rows(rows,daily):
    events=list(daily);coverage={}
    for frame in (15,30,60):
        bars,missing=aggregate(rows,frame);s,levels=signals(bars,frame);events.extend(s)
        coverage[str(frame)]=dict(bars=len(bars),incomplete_days=missing,first=bars[0]['time'] if bars else None,last=bars[-1]['time'] if bars else None,signals=len(s),levels=levels)
    merged=integrate(events);return dict(coverage=coverage,events=merged,candidates=candidates(merged))
def worker(code):
    site=ROOT/'site';cache=ROOT/'data/v420_cache';p=cache/f'{code}.csv';manual=ROOT/'data/v410_intraday'/f'{code}.csv';status='manual';rows=[]
    if manual.exists():rows=read_bars(manual,ASOF)
    else:
        status='cache';incoming=cache/f'{code}.incoming.csv'
        if not p.exists() or os.environ.get('V420_REFRESH')=='1':
            try:
                subprocess.run([sys.executable,__file__,'fetch',code,str(incoming)],check=True,timeout=45)
                fresh=read_bars(incoming,ASOF)
                if fresh:
                    old=read_bars(p,ASOF) if p.exists() else []
                    merged={r['time']:r for r in old};merged.update({r['time']:r for r in fresh});write(p,sorted(merged.values(),key=lambda r:r['time']));status='provider'
                else:status='provider_no_rows_in_window'
            except (subprocess.SubprocessError,ValueError,OSError) as e:status='provider_failed_'+type(e).__name__
            finally:incoming.unlink(missing_ok=True)
        if p.exists():rows=read_bars(p,ASOF)
    old=json.loads((site/'research_v380.json').read_text(encoding='utf8')).get(code,{})
    daily=[e for e in daily_signals(old.get('events',[])) if e['time']<=ASOF.strftime('%Y-%m-%d %H:%M')]
    result=analyze_rows(rows,daily);result.update(source=status,minute_rows=len(rows),daily_archive_signals=len(daily),coverage_warning='Recent or partial history; missing trading days not certified',input_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest());return result

def main():
    site=ROOT/'site';out={}
    for code in INDICES:
        try:
            r=subprocess.run([sys.executable,__file__,'worker',code],capture_output=True,text=True,timeout=120,check=True);out[code]=json.loads(r.stdout)
        except (subprocess.SubprocessError,ValueError) as e:out[code]=dict(source='worker_failed',error=str(e),coverage={},events=[],candidates=[])
    result=dict(decision='DO_NOT_PROMOTE',production='V2.8.1_UNCHANGED',asof=ASOF.isoformat(),indices=out)
    (site/'research_v420.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    with (site/'research_v420.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['code','availability','classification','frames','types'])
        for code,a in out.items():
            for e in a['candidates']:w.writerow([code,e['time'],e['classification'],'+'.join(e['frames']),'+'.join(sorted({t for x in e['evidence'] for t in x['types']}))])
if __name__=='__main__':
    if len(sys.argv)>1:
        assert sys.argv[2] in INDICES
        if sys.argv[1]=='fetch':fetch(sys.argv[2],Path(sys.argv[3]))
        elif sys.argv[1]=='worker':print(json.dumps(worker(sys.argv[2]),allow_nan=False))
    else:main()
