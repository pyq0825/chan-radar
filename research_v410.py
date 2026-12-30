import csv,json,hashlib
from pathlib import Path
from datetime import datetime,timedelta,timezone
from interface_v410 import read_bars,aggregate,signals,daily_signals,integrate,read_csv,compare_exports
from gate_v400 import INDICES
ROOT=Path(__file__).resolve().parent

def main():
    site=ROOT/'site';data=ROOT/'data';source=(site/'research_v380.json').read_bytes();archive=json.loads(source);out={}
    # Only completed historical trading days; no future rows.
    asof=datetime(2026,12,25,15,0)
    for code in INDICES:
        old=archive.get(code,{});events=[e for e in daily_signals(old.get('events',[])) if e['time']<=asof.strftime('%Y-%m-%d %H:%M')];coverage={'D':dict(status=old.get('status','missing'),signals=len(events))};p=data/'v410_intraday'/f'{code}.csv'
        if p.exists():
            try:
                rows=read_bars(p,asof);local=[];input_hash=hashlib.sha256(p.read_bytes()).hexdigest()
                for frame in (15,30,60):
                    bars,missing=aggregate(rows,frame);s,levels=signals(bars,frame);local.extend(s);coverage[str(frame)]=dict(status='ok' if bars else 'no_complete_days',bars=len(bars),incomplete_days=missing,first=bars[0]['time'] if bars else None,last=bars[-1]['time'] if bars else None,input_sha256=input_hash,levels=levels,signals=len(s))
                events.extend(local)
            except Exception as e:
                for frame in (15,30,60):coverage[str(frame)]=dict(status='invalid_input: '+str(e))
        else:
            for frame in (15,30,60):coverage[str(frame)]=dict(status='waiting_for_15m_csv')
        out[code]=dict(coverage=coverage,events=integrate(events))
    comparison=compare_exports(*(read_csv(data/f'v410_{k}.csv') for k in ('official','shadow','coverage')))
    result=dict(mode='offline_research_only',production='V2.8.1_UNCHANGED',decision='DO_NOT_PROMOTE',asof=asof.isoformat(),source_sha256=hashlib.sha256(source).hexdigest(),indices=out,comparison=comparison)
    (site/'research_v410.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    with (site/'research_v410.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['code','availability','side','classification','frames'])
        for code,a in out.items():
            for e in a['events']:w.writerow([code,e['time'],e['side'],e['classification'],'+'.join(e['frames'])])
if __name__=='__main__':main()
