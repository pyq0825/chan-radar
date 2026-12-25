import json,os
from pathlib import Path
from collections import Counter
import pandas as pd
import research_v19 as old
from engine_v20 import structures,setups
b=old.b; v=old.v
STAGES=['requested','valid','fractals','pens','zones','first_buy','candidate','cross_verified','level1','level2','level3','cost_pass','final']

def evaluate(d,m,days,calendar):
    syn=b.aggregate(m); stats=Counter(); reasons=Counter(); events=[]; seen=set(); detail=[]
    for day in pd.to_datetime(calendar[-days:]):
        stats['requested']+=1
        raw=d[d.date<=day].tail(250).reset_index(drop=True); sd=syn[syn.date<=day].tail(250).reset_index(drop=True)
        if len(raw)<40 or len(sd)<40 or raw.date.iloc[-1]!=day or sd.date.iloc[-1]!=day: reasons['missing_or_short']+=1; continue
        rr=raw[raw.date>=sd.date.min()]; cmp=rr.merge(sd,on='date',suffixes=('_raw','_syn'))
        expected={x for x in calendar if str(sd.date.min().date())<=x<=str(day.date())}
        if set(sd.date.dt.strftime('%Y-%m-%d'))!=expected or len(cmp)!=len(sd) or len(rr)!=len(sd): reasons['session_gap']+=1; continue
        if ((cmp.close_raw-cmp.close_syn).abs()>.01+1e-9).any(): reasons['close_mismatch']+=1; continue
        stats['valid']+=1; st=structures(sd); cand,first=setups(sd,st); rc,_=setups(raw); other={s['signal']:s for s in rc}
        for key,ok in [('fractals',st['fractals']),('pens',len(st['stable'])>=2),('zones',st['zones']),('first_buy',first),('candidate',cand)]: stats[key]+=bool(ok)
        passed=set(); mp=m[m.time<day+pd.Timedelta(days=1)]
        for s in cand:
            t=other.get(s['signal'])
            if not t or abs(t['invalid']-s['invalid'])>.01 or t['start']!=s['start']:
                reasons['structure_conflict']+=1; detail.append(dict(day=str(day.date()),signal=s['signal'],raw_invalid=t['invalid'] if t else None,syn_invalid=s['invalid'],raw_start=t['start'] if t else None,syn_start=s['start'])); continue
            passed.add('cross_verified'); x=v.confirm(s,mp,sd,raw)
            if not x: reasons['minute_invalid']+=1; continue
            if x['status']=='数据差异待确认': reasons['minute_conflict']+=1; continue
            level=x.get('level',0)
            for i in range(1,level+1): passed.add('level'+str(i))
            if x.get('confirm_cost') is not None and x['confirm_cost']<=5: passed.add('cost_pass')
            if x['status']!='刚刚确认': reasons[x['status']]+=1; continue
            passed.add('final'); key=(x['signal'],x['buy_date'],x['confirm_time'])
            if key in seen: continue
            seen.add(key); events.append(dict(observed=str(day.date()),signal=x['signal'],buy_date=x['buy_date'],confirm_time=x['confirm_time'],cost=x['confirm_cost'],markout=old.metrics(d,day)))
        for k in passed: stats[k]+=1
    return dict(funnel={k:stats[k] for k in STAGES},reasons=dict(reasons),events=events,conflicts=detail)

def run():
    days=int(os.getenv('REPLAY_DAYS','30')); assert days in (30,60,120)
    now=b.r.dt.datetime.now(b.r.ZoneInfo('Asia/Shanghai')); cutoff=now.date() if now.hour>=18 else now.date()-b.r.dt.timedelta(days=1)
    requested_end=os.getenv('REPLAY_END','').strip()
    if requested_end: cutoff=min(cutoff,pd.Timestamp(requested_end).date())
    lg=b.r.bs.login();
    if lg.error_code!='0': raise RuntimeError(lg.error_msg)
    result=dict(window=days,stocks=[],errors=[],pool=old.POOL)
    try:
        cal=b.r.bs.query_trade_dates(start_date=str(cutoff-b.r.dt.timedelta(days=900)),end_date=str(cutoff)); dates=[]
        while cal.next():
            row=cal.get_row_data()
            if row[1]=='1': dates.append(row[0])
        if cal.error_code!='0' or not dates: raise RuntimeError('calendar unavailable')
        result['market_date']=dates[-1]
        for code,name in old.POOL.items():
            try:
                symbol=('sh.' if code.startswith('6') else 'sz.')+code; start=dates[max(0,len(dates)-days-260)]
                d=b.fetch(symbol,'d',start,dates[-1]); m=b.fetch(symbol,'30',start,dates[-1]); syn=b.aggregate(m)
                if syn.empty or str(syn.date.iloc[-1].date())!=dates[-1] or str(d.date.iloc[-1].date())!=dates[-1]: raise ValueError('stale')
                x=evaluate(d,m,days,dates); baseline,_,valid=old.replay(d,m,days); sd=syn.tail(250).reset_index(drop=True); st=structures(sd)
                p=[dict(date=str(sd.date.iloc[q['i']]),price=q['price'],type=q['t']) for q in st['stable']]; zones=[dict(start=str(sd.date.iloc[z['start']]),end=str(sd.date.iloc[z['end']]),zd=z['zd'],zg=z['zg']) for z in st['zones']]
                x.update(code=code,name=name,baseline_count=len(baseline),baseline_valid=valid,chart=b.bars(sd,'date'),pivots=p,zones=zones,segments=len(st['segments']))
                result['stocks'].append(x); print('V20',code,x['funnel'],flush=True)
            except Exception as e: result['errors'].append(dict(code=code,error=str(e))); print('V20_ERROR',code,e,flush=True)
    finally: b.r.bs.logout()
    if not result['stocks']: raise RuntimeError('No valid stocks')
    Path('site/research_v20.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
if __name__=='__main__': run()
