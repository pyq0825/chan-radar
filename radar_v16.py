import json, os, time, math
from pathlib import Path
import pandas as pd
import radar_v15 as v
import radar_v13 as r
from multilevel import aggregate,setups,confirm,SLOTS

BASE=Path('history_cache'); BASE.mkdir(exist_ok=True)
def fetch(code,freq,start,end):
    fields='date,open,high,low,close,volume' if freq=='d' else 'date,time,open,high,low,close,volume'
    rs=r.bs.query_history_k_data_plus(code,fields,start_date=str(start),end_date=str(end),frequency=freq,adjustflag='2')
    if rs.error_code!='0': raise RuntimeError(rs.error_msg)
    rows=[]
    while rs.next(): rows.append(rs.get_row_data())
    if rs.error_code!='0': raise RuntimeError(rs.error_msg)
    d=pd.DataFrame(rows,columns=rs.fields)
    if d.empty: raise ValueError('empty data')
    d['date']=pd.to_datetime(d.date)
    if freq=='30': d['time']=pd.to_datetime(d.time.str[:14],format='%Y%m%d%H%M%S')
    for c in ['open','high','low','close','volume']: d[c]=pd.to_numeric(d[c],errors='raise')
    if not d[['open','high','low','close','volume']].apply(lambda x:x.map(math.isfinite)).all().all() or (d[['open','high','low','close']]<=0).any().any() or (d.volume<0).any() or (d.high<d[['open','close','low']].max(axis=1)).any() or (d.low>d[['open','close']].min(axis=1)).any(): raise ValueError('invalid OHLCV')
    key='date' if freq=='d' else 'time'
    if d[key].duplicated().any(): raise ValueError('duplicate bars')
    return d.sort_values(key).reset_index(drop=True)
def history(code,freq,end):
    key='date' if freq=='d' else 'time'; p=BASE/f'v16_{code}_{freq}.csv'; start=pd.Timestamp(end)-pd.Timedelta(days=430); old=None
    if p.exists():
        try: old=pd.read_csv(p,parse_dates=['date']+(['time'] if freq=='30' else []))
        except Exception: old=None
    a=start if old is None or old.empty else max(start,old.date.max()-pd.Timedelta(days=12))
    fresh=fetch(code,freq,a.date(),end)
    if old is not None and not old.empty:
        overlap=old.merge(fresh,on=key,suffixes=('_a','_b'))
        if overlap.empty or any(((overlap[c+'_a']-overlap[c+'_b']).abs()>0.00011).any() for c in ['open','high','low','close']): fresh=fetch(code,freq,start.date(),end)
        else: fresh=pd.concat([old,fresh]).drop_duplicates(key,keep='last').sort_values(key)
    fresh=fresh[(fresh.date>=start)&(fresh.date<=pd.Timestamp(end))].reset_index(drop=True); fresh.to_csv(p,index=False); return fresh

def bars(d,key):
    return [[str(x[key]),float(x.open),float(x.high),float(x.low),float(x.close),float(x.volume)] for _,x in d.tail(250 if key=='date' else 320).iterrows()]

def stock_group():
    rank=v.ranking('stock') if r.MODE!='probe' else {'items':[],'rank_time':v.now()}; items=rank['items'][:r.TOP]; rows=[]; valid=checked=fail=0
    if r.MODE=='probe': items=[dict(code='000603',name='盛达资源'),dict(code='002239',name='奥特佳')]
    lg=r.bs.login()
    if lg.error_code!='0': raise RuntimeError(lg.error_msg)
    try:
        now=r.dt.datetime.now(r.ZoneInfo('Asia/Shanghai')); cutoff=now.date() if now.hour>=18 else now.date()-r.dt.timedelta(days=1)
        cal=r.bs.query_trade_dates(start_date=str(cutoff-r.dt.timedelta(days=450)),end_date=str(cutoff)); dates=[]
        while cal.next():
            a=cal.get_row_data()
            if a[1]=='1': dates.append(a[0])
        if cal.error_code!='0' or not dates: raise RuntimeError('calendar unavailable')
        end=dates[-1]
        for i,item in enumerate(items,1):
            code=str(item['code']); symbol=('sh.' if code.startswith('6') else 'sz.')+code
            try:
                d=history(symbol,'d',end).tail(250).reset_index(drop=True)
                if len(d)<40 or str(d.date.iloc[-1].date())!=end or d.volume.iloc[-1]<=0: raise ValueError('daily stale or suspended')
                cand=setups(d); valid+=1
                if cand or r.MODE=='probe':
                    try:
                        m=history(symbol,'30',end); syn=aggregate(m)
                        if syn.empty or str(syn.date.iloc[-1].date())!=end: raise ValueError('minute stale')
                        # Require every exchange day from the earliest setup anchor onward.
                        start=min((s['anchor'] for s in cand),default=dates[-20]); need={x for x in dates if x>=start}; have=set(syn.date.dt.strftime('%Y-%m-%d'))
                        if not need<=have: raise ValueError('incomplete structure history')
                        raw=d[d.date>=syn.date.min()]; comp=raw.merge(syn,on='date',suffixes=('_raw','_syn'))
                        if comp.empty or ((comp.close_raw-comp.close_syn).abs()>0.01).any(): raise ValueError('daily/minute close mismatch')
                        checked+=1
                        ss=setups(syn.tail(250)); raw_types={s['signal'] for s in cand}
                        for s in ss:
                            if s['signal'] not in raw_types: continue
                            x=confirm(s,m,syn,d)
                            if x:
                                counterpart=next(t for t in cand if t['signal']==s['signal'])
                                if abs(counterpart['invalid']-s['invalid'])>.01 or counterpart['start']!=s['start']: x['status']='数据差异待确认'; x['verification']='未确认'
                                x.update(code=code,name=item['name'],kind='stock',rank=i,chart_daily=bars(syn,'date'),chart_minute=bars(m,'time')); rows.append(x)
                    except Exception as e:
                        fail+=1; print('MINUTE_ERROR',code,e,flush=True)
                        for s in cand: rows.append(dict(s,code=code,name=item['name'],kind='stock',rank=i,status='30分钟未验证',verification='未验证',price=float(d.close.iloc[-1]),time=end,chart_daily=bars(d,'date')))
            except Exception as e: print('DAILY_ERROR',code,e,flush=True)
            print('PROGRESS stock',i,len(items),'daily_valid',valid,'minute_valid',checked,'minute_fail',fail,flush=True)
    finally: r.bs.logout()
    if not items or valid/len(items)<.8 or (checked+fail and checked/(checked+fail)<.8): raise RuntimeError('stock coverage below 80%')
    return rows,dict(kind='stock',total=len(items),valid=valid,cache=0,minute_valid=checked,minute_fail=fail,updated=v.now(),rank_time=rank['rank_time'],rank_cached=rank.get('rank_cached',False),market_date=end,status='updated'),{}

if __name__=='__main__':
    old=v.group
    v.group=lambda k:stock_group() if k=='stock' else old(k)
    v.main()
