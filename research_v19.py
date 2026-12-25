import json, os, math
from pathlib import Path
import pandas as pd
import radar_v18 as v
b=v.base
HORIZONS=(1,3,5,10,20)
POOL={'000603':'盛达资源','002239':'奥特佳','600487':'亨通光电','300548':'长芯博创','300674':'宇信科技','601398':'工商银行','600036':'招商银行','600900':'长江电力','002368':'太极股份','600176':'中国巨石'}

def metrics(d,day):
    # Next trading session open, close-to-close markout on holding session N.
    f=d[d.date>pd.Timestamp(day)].reset_index(drop=True)
    if f.empty: return {}
    if f.volume.iloc[0]<=0: return {'entry_status':'suspended'}
    entry=float(f.open.iloc[0]); out={'entry_date':str(f.date.iloc[0].date()),'entry':entry}
    for n in HORIZONS:
        if len(f)<n or (f.volume.iloc[:n]<=0).any(): continue
        g=f.iloc[:n]; close=g.close.astype(float); peak=close.cummax().clip(lower=entry)
        out[str(n)]={'return':round((close.iloc[-1]/entry-1)*100,3),'mfe':round((g.high.max()/entry-1)*100,3),'mae':round((g.low.min()/entry-1)*100,3),'mdd':round((close/peak-1).min()*100,3)}
    return out

def diagnostics(raw,syn):
    x=raw.merge(syn,on='date',suffixes=('_raw','_syn'))
    return {'days':len(x),'max_diff':{c:round(float((x[c+'_raw']-x[c+'_syn']).abs().max()),6) for c in ('open','high','low','close') if len(x)},'different_days':int(((x.high_raw-x.high_syn).abs().gt(.01)|(x.low_raw-x.low_syn).abs().gt(.01)).sum())}

def replay(d,m,days):
    syn=b.aggregate(m); findings=[]; seen=set(); diag=[]
    if syn.empty: return findings,diag,0
    candidates=list(syn.date.iloc[-days:]); tested=0
    for day in candidates:
        raw=d[d.date<=day].tail(250).reset_index(drop=True); daily=syn[syn.date<=day].tail(250).reset_index(drop=True)
        if len(raw)<40 or len(daily)<40 or raw.date.iloc[-1]!=day: continue
        # Require matching sessions in the analysis window and consistent close.
        rr=raw[raw.date>=daily.date.min()]; cmp=rr.merge(daily,on='date',suffixes=('_raw','_syn'))
        if len(cmp)!=len(daily) or len(rr)!=len(daily) or ((cmp.close_raw-cmp.close_syn).abs()>.01).any(): continue
        tested+=1; raw_s={s['signal']:s for s in b.setups(raw)}
        for s in b.setups(daily):
            other=raw_s.get(s['signal']); mp=m[m.time<day+pd.Timedelta(days=1)]
            if other is None or abs(other['invalid']-s['invalid'])>.01 or other['start']!=s['start']:
                diag.append({'date':str(day.date()),'signal':s['signal'],'raw_invalid':other['invalid'] if other else None,'synthetic_invalid':s['invalid'],'raw_start':other['start'] if other else None,'synthetic_start':s['start']}); continue
            x=v.confirm(s,mp,daily,raw)
            if not x or x['status']!='刚刚确认' or not x.get('confirm_time'): continue
            key=(x['signal'],x['buy_date'],x['confirm_time'])
            if key in seen: continue
            seen.add(key); findings.append({'observed':str(day.date()),'signal':x['signal'],'buy_date':x['buy_date'],'confirm_time':x['confirm_time'],'cost':x.get('confirm_cost'),'level':x.get('level'),'invalid':x['invalid'],'markout':metrics(d,day)})
    return findings,diag,tested

def run():
    days=int(os.getenv('REPLAY_DAYS','30')); assert days in (30,60,120,250)
    now=b.r.dt.datetime.now(b.r.ZoneInfo('Asia/Shanghai')); cutoff=now.date() if now.hour>=18 else now.date()-b.r.dt.timedelta(days=1)
    lg=b.r.bs.login();
    if lg.error_code!='0': raise RuntimeError(lg.error_msg)
    result={'window':days,'pool':POOL,'method':'Fixed sample, daily close observation, next session open markout; retrospective adjusted data; no costs or execution guarantee.','stocks':[],'signals':[],'errors':[]}
    try:
        cal=b.r.bs.query_trade_dates(start_date=str(cutoff-b.r.dt.timedelta(days=900)),end_date=str(cutoff)); dates=[]
        while cal.next():
            a=cal.get_row_data()
            if a[1]=='1': dates.append(a[0])
        if cal.error_code!='0' or not dates: raise RuntimeError('calendar unavailable')
        end=dates[-1]; result['market_date']=end
        for code,name in POOL.items():
            try:
                symbol=('sh.' if code.startswith('6') else 'sz.')+code
                start=dates[max(0,len(dates)-days-260)]
                d=b.fetch(symbol,'d',start,end); m=b.fetch(symbol,'30',start,end); syn=b.aggregate(m)
                if syn.empty or str(syn.date.iloc[-1].date())!=end or str(d.date.iloc[-1].date())!=end: raise ValueError('stale data')
                events,conflicts,tested=replay(d,m,days)
                rawset=b.setups(d.tail(250).reset_index(drop=True)); synset=b.setups(syn.tail(250).reset_index(drop=True))
                result['stocks'].append(dict(code=code,name=name,price=float(d.close.iloc[-1]),tested=tested,diagnostics=diagnostics(d.tail(days),syn.tail(days)),conflicts=conflicts,raw_candidates=[x['signal'] for x in rawset],synthetic_candidates=[x['signal'] for x in synset],chart_daily=b.bars(d,'date'),chart_minute=b.bars(m,'time')))
                for x in events: x.update(code=code,name=name); result['signals'].append(x)
                print('REPLAY',code,tested,len(events),flush=True)
            except Exception as e: result['errors'].append({'code':code,'error':str(e)}); print('REPLAY_ERROR',code,e,flush=True)
    finally: b.r.bs.logout()
    if not result['stocks']: raise RuntimeError('No valid replay data')
    Path('site/research_v19.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
if __name__=='__main__': run()
