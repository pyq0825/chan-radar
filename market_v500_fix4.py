"""Bounded PyTDX index history probe, preserving separately verified days."""
import math,sys,time,json,subprocess,os
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from market_v500_fix3 import ROOT,CODES,END,merge,atomic_json,backfill,FIELDS
from research_v420 import ASOF,write
from interface_v410 import read_bars
from market_v500_fix1 import check_minutes,daily_load

def market_code(code):
    if code not in CODES:raise ValueError('index only')
    num,ex=code.split('.');return (1 if ex=='SH' else 0),num

def aggregate5(raw):
    unique={};bad=set()
    for x in raw:
        t=datetime.strptime(str(x['datetime'])[:16],'%Y-%m-%d %H:%M');day=t.date().isoformat();m=t.hour*60+t.minute
        if not '2024-01-01'<=day<=END or t.weekday()>4:continue
        base=570 if 570<m<=690 else 780 if 780<m<=900 else -1
        if base<0 or (m-base)%5:bad.add(day);continue
        v=tuple(float(x[k]) for k in FIELDS[1:]);o,h,l,c=v
        if not all(math.isfinite(p) and p>0 for p in v) or h<max(v) or l>min(v):bad.add(day);continue
        if t in unique and unique[t]!=v:bad.add(day)
        unique[t]=v
    groups=defaultdict(list)
    for t,v in sorted(unique.items()):
        if t.date().isoformat() in bad:continue
        m=t.hour*60+t.minute;base=570 if m<=690 else 780;end=base+((m-base+14)//15)*15;key=t.strftime('%Y-%m-%d')+' %02d:%02d'%(end//60,end%60);groups[key].append(v)
    return [dict(time=k,open=v[0][0],high=max(a[1] for a in v),low=min(a[2] for a in v),close=v[-1][3]) for k,v in sorted(groups.items()) if len(v)==3]

def collect(api,code,pages,pause=.35):
    market,num=market_code(code);rows=[];seen=set();reason='page_budget';count=0
    for i in range(pages):
        batch=api.get_index_bars(0,market,num,i*800,800)
        if batch is None:reason='request_failed';break
        if not batch:reason='empty_page';break
        keys={str(r['datetime']) for r in batch}
        if keys<=seen:reason='repeated_page';break
        seen.update(keys);rows.extend(batch);count+=1
        if min(keys)[:10]<'2024-01-01':reason='start_reached';break
        if pause:time.sleep(pause)
    return rows,dict(pages=count,stop=reason,first=min(seen) if seen else None,last=max(seen) if seen else None,raw_bars=len(seen))

def fetch(code,pages,path,meta):
    from pytdx.hq import TdxHq_API
    from pytdx.config.hosts import hq_hosts
    errors=[];results=[];best=[]
    for name,host,port in list(hq_hosts)[:3]:
        api=TdxHq_API(heartbeat=False,auto_retry=False,raise_exception=True)
        try:
            if not api.connect(host,port,time_out=3):raise RuntimeError('connect failed')
            raw,info=collect(api,code,pages);rows=aggregate5(raw);info.update(server=name,host=host,port=port,rows15=len(rows));results.append(info)
            if len(rows)>len(best):best=rows;write(path,best)
            atomic_json(meta,dict(servers=results,errors=errors))
            if rows:break
        except Exception as e:errors.append(dict(server=name,reason=str(e)[-400:]));atomic_json(meta,dict(servers=results,errors=errors))
        finally:
            try:api.disconnect()
            except Exception:pass
    if not best:raise RuntimeError('no usable 15m bars')

def worker(code,pages):
    # Fix3 recovery only, no BaoStock minute requests.
    baseline=backfill(code,0);daily,source,errors=daily_load(code)
    if daily is None:return dict(status='missing_daily',errors=errors,covered=baseline.get('covered',0))
    bars=[dict(day=str(t.date()),**{k:float(r[k]) for k in FIELDS[1:]}) for t,r in daily.iterrows() if '2024-01-01'<=str(t.date())<=END];days={r['day'] for r in bars};cache=ROOT/'data/v500_fix4_cache';cache.mkdir(parents=True,exist_ok=True);p=cache/f'{code}.csv';rows=[]
    for f in (p,ROOT/'data/v500_fix3_cache'/f'{code}.csv'):
        if f.exists():
            try:rows=merge(rows,check_minutes(read_bars(f,ASOF),bars)[0])
            except Exception as e:errors.append(str(e))
    initial=len({r['time'][:10] for r in rows});tmp=cache/f'{code}.incoming.csv';meta=cache/f'{code}.probe.json';meta.unlink(missing_ok=True);tmp.unlink(missing_ok=True)
    if rows:write(p,rows)
    if initial<len(days) and pages:
        try:subprocess.run([sys.executable,__file__,'fetch',code,str(pages),str(tmp),str(meta)],timeout=150,check=True,capture_output=True,text=True)
        except Exception as e:errors.append(str(getattr(e,'stderr',None) or e)[-1000:])
        if tmp.exists():
            try:
                fresh,rejected=check_minutes(read_bars(tmp,ASOF),bars);rows=merge(rows,fresh);errors.append('PyTDX rejected complete days: '+str(len(rejected)))
                if rows:write(p,rows)
            except Exception as e:errors.append(str(e))
            finally:tmp.unlink(missing_ok=True)
    covered={r['time'][:10] for r in rows};missing=sorted(days-covered);return dict(status='complete' if not missing else 'partial' if covered else 'missing',expected=len(days),initial=initial,added=len(covered)-initial,covered=len(covered),coverage_pct=100*len(covered)/len(days) if days else 0,first=min(covered) if covered else None,last=max(covered) if covered else None,missing_days=missing,probe=json.loads(meta.read_text()) if meta.exists() else {},errors=errors)
if __name__=='__main__':
    if sys.argv[1]=='fetch':fetch(sys.argv[2],int(sys.argv[3]),Path(sys.argv[4]),Path(sys.argv[5]))
