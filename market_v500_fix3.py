"""Bounded monthly backfill. Existing Fix2 modules are loaded only at runtime."""
import calendar,csv,json,os,sys,subprocess,time
from pathlib import Path
from datetime import datetime
from collections import defaultdict
ROOT=Path(__file__).resolve().parent
CODES=('000001.SH','000300.SH','399006.SZ','000985.SH')
END='2026-12-25'
FIELDS=('time','open','high','low','close')
def month_tasks(days,covered):
    groups=defaultdict(list)
    for d in sorted(set(days)-set(covered)):groups[d[:7]].append(d)
    return [(m,ds[0],ds[-1],len(ds)) for m,ds in sorted(groups.items())]
def merge(old,new):
    # Existing verified days win; never mix different vendors within one day.
    days={r['time'][:10] for r in old};out={r['time']:r for r in old}
    out.update({r['time']:r for r in new if r['time'][:10] not in days})
    return sorted(out.values(),key=lambda r:r['time'])
def atomic_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding='utf8');tmp.replace(path)
def fetch(code,start,end,path):
    import baostock as bs
    login=bs.login()
    if login.error_code!='0':raise RuntimeError(login.error_msg)
    try:
        num,ex=code.split('.');r=bs.query_history_k_data_plus(ex.lower()+'.'+num,'date,time,open,high,low,close',start_date=start,end_date=end,frequency='15',adjustflag='3');rows=[]
        while r.error_code=='0' and r.next():
            d,t,o,h,l,c=r.get_row_data();stamp=datetime.strptime(t[:14],'%Y%m%d%H%M%S').strftime('%Y-%m-%d %H:%M')
            if start<=stamp[:10]<=end:rows.append(dict(time=stamp,open=float(o),high=float(h),low=float(l),close=float(c)))
        if r.error_code!='0':raise RuntimeError(r.error_msg)
    finally:bs.logout()
    from research_v420 import write
    if not rows:raise ValueError('empty response')
    write(path,rows)
def backfill(code,budget=8):
    from market_v500_fix1 import daily_load,check_minutes
    from market_v500_fix2 import convert_lc5
    from interface_v410 import read_bars
    from research_v420 import write,ASOF
    cache=ROOT/'data/v500_fix3_cache';cache.mkdir(parents=True,exist_ok=True);p=cache/f'{code}.csv';state=cache/f'{code}.json';daily,source,errors=daily_load(code)
    if daily is None:return dict(status='missing_daily',errors=errors,covered=0)
    bars=[dict(day=str(t.date()),**{k:float(r[k]) for k in FIELDS[1:]}) for t,r in daily.iterrows() if '2024-01-01'<=str(t.date())<=END];days={r['day'] for r in bars};rows=[];history={}
    if state.exists():
        try:history=json.loads(state.read_text()).get('months',{})
        except Exception:pass
    paths=[p,ROOT/'data/v410_intraday'/f'{code}.csv']+[ROOT/f'data/{v}_cache'/f'{code}.csv' for v in ('v500_fix2','v500_fix1','v500','v430','v420')]
    for f in paths:
        if f.exists():
            try:rows=merge(rows,check_minutes(read_bars(f,ASOF),bars)[0])
            except Exception as e:errors.append(str(e))
    # Fix2 published chart contains original 15m OHLC: recover even if Actions cache expired.
    prior=ROOT/'site/research_v500_fix2.json'
    if prior.exists():
        try:
            old=json.loads(prior.read_text(encoding='utf8'))['indices'][code]['charts']['15']['bars'];recovered=[dict(time=r['day'],**{k:r[k] for k in FIELDS[1:]}) for r in old];tmp=cache/f'{code}.recover.csv';write(tmp,recovered);rows=merge(rows,check_minutes(read_bars(tmp,ASOF),bars)[0]);tmp.unlink(missing_ok=True)
        except Exception as e:errors.append('archive: '+str(e))
    td=ROOT/'data/tdx_lc5'/f'{code}.lc5'
    if td.exists():
        try:rows=merge(rows,check_minutes(convert_lc5(td),bars)[0])
        except Exception as e:errors.append('tdx: '+str(e))
    if rows:write(p,rows)
    covered={r['time'][:10] for r in rows};initial=len(covered);tasks=month_tasks(days,covered)
    # Prioritize never attempted months, then the least-recently attempted ones.
    tasks.sort(key=lambda t:(history.get(t[0],{}).get('attempts',0),history.get(t[0],{}).get('last_attempt',0),t[0]));tmp=cache/f'{code}.incoming.csv'
    def snapshot():
        missing=sorted(days-covered);return dict(status='complete' if not missing else 'partial' if covered else 'missing',daily_source=source,expected=len(days),covered=len(covered),initial=initial,added=len(covered)-initial,coverage_pct=100*len(covered)/len(days) if days else 0,missing_days=missing,months=history,errors=errors)
    atomic_json(state,snapshot())
    for month,start,end,n in tasks[:budget]:
        item=dict(attempts=history.get(month,{}).get('attempts',0)+1,last_attempt=time.time(),start=start,end=end,missing_before=n)
        try:
            tmp.unlink(missing_ok=True);subprocess.run([sys.executable,__file__,'fetch',code,start,end,str(tmp)],timeout=25,check=True,capture_output=True,text=True);fresh,rejected=check_minutes(read_bars(tmp,ASOF),bars);before=len(covered);rows=merge(rows,fresh);covered={r['time'][:10] for r in rows};item.update(status='added' if len(covered)>before else 'no_new_verified_days',added=len(covered)-before,rejected=len(rejected));
            if rows:write(p,rows)
        except Exception as e:item.update(status='failed',error=str(getattr(e,'stderr',None) or e)[-800:])
        finally:tmp.unlink(missing_ok=True)
        history[month]=item;atomic_json(state,snapshot());time.sleep(1)
    return snapshot()
if __name__=='__main__':
    if sys.argv[1]=='fetch' and sys.argv[2] in CODES:fetch(sys.argv[2],sys.argv[3],sys.argv[4],Path(sys.argv[5]))
