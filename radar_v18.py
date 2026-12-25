import json, os
from pathlib import Path
import pandas as pd
import radar_v16 as base

WATCH={'000603':'盛达资源','002239':'奥特佳'}
old_confirm=base.confirm
old_rank=base.v.ranking

def confirm(s,m,d,raw):
    result=old_confirm(s,m,d,raw)
    if result is None: return None
    m=m.sort_values('time').reset_index(drop=True)
    dif=m.close.ewm(span=12,adjust=False).mean()-m.close.ewm(span=26,adjust=False).mean()
    hist=2*(dif-dif.ewm(span=9,adjust=False).mean())
    start=pd.Timestamp(s['start']); ready=pd.Timestamp(s['ready'])+pd.Timedelta(hours=15)
    lows=[]; highs=[]; k=None; local=major=None; first=second=third=None
    for i in range(len(m)):
        c=m.iloc[i]
        if c.time>=start and (k is None or c.low<m.low.iloc[k]):
            k=i; local=major=None; first=second=third=None
        if i<2: continue
        a,b,c=m.iloc[i-2],m.iloc[i-1],m.iloc[i]; j=i-1
        if b.high>max(a.high,c.high) and b.low>max(a.low,c.low): highs.append(j)
        if b.low<min(a.low,c.low) and b.high<min(a.high,c.high):
            prev=[l for l in lows if 4<=j-l<=48]
            if k==j and prev and c.time>=ready:
                l=prev[-1]
                weak=(b.low<m.low.iloc[l] and dif.iloc[j]>dif.iloc[l]) or (hist.iloc[l]<hist.iloc[j]<0)
                if weak:
                    first=i
                    local=float(max(a.high,b.high,c.high))
                    hs=[h for h in highs if 4<=j-h<=48]
                    major=float(m.high.iloc[hs[-1]]) if hs else None
            lows.append(j)
        if first is not None and i>first:
            if second is None and c.close>local: second=i
            if third is None and major is not None and c.close>max(major,local): third=i
    if k is None: return None
    origin=float(m.low.iloc[k]); price=float(m.close.iloc[-1]); change=(price/origin-1)*100
    cost=(local/origin-1)*100 if local is not None else None
    cp=float(m.close.iloc[second]) if second is not None else None
    cc=(price/cp-1)*100 if cp else None
    age=len(m)-1-second if second is not None else None
    days=int((d.date>=m.time.iloc[k].normalize()).sum())
    status='刚刚确认' if second is not None else '即将确认' if first is not None else '形成中'
    if result['status']=='数据差异待确认': status=result['status']
    elif change>5 or (cc is not None and cc>3) or result['distance']>10: status='已远离买点'
    elif cost is not None and cost>5: status='确认成本过高'
    elif days>3 or (age is not None and age>16): status='已确认' if second is not None else '历史候选'
    result.update(algorithm='1.8',status=status,origin=origin,buy_date=str(m.time.iloc[k]),trigger=local,major_trigger=major,confirm_cost=round(cost,2) if cost is not None else None,to_trigger=round((local/price-1)*100,2) if local else None,level=3 if third is not None and second is not None else 2 if second is not None else 1 if first is not None else 0,momentum_weakening=first is not None,confirm_time=str(m.time.iloc[second]) if second is not None else None,confirm_price=cp,change=round(change,2),confirm_change=round(cc,2) if cc is not None else None,age=age,verification='V1.8近似确认' if second is not None and status!='数据差异待确认' else '未确认')
    return result

def stock_group():
    rows,report,members=base.stock_group()
    if base.r.MODE=='probe': return rows,report,members
    # Separate watch scan, independent of turnover rank; reuse existing cache.
    top=base.r.TOP
    try:
        base.r.TOP=len(WATCH)
        base.v.ranking=lambda k:{'items':[dict(code=c,name=n) for c,n in WATCH.items()],'rank_time':base.v.now()}
        wr,rep,_=base.stock_group()
        for x in wr:
            existing=next((r for r in rows if r['code']==x['code'] and r['signal']==x['signal']),None)
            if existing: existing['watch']=True
            else: x.update(watch=True,rank=None); rows.append(x)
        report['watch_status']='updated'; report['watch_valid']=rep['valid']
    except Exception as e:
        report['watch_status']='failed: '+str(e); print('WATCH_ERROR',e)
    finally:
        base.r.TOP=top; base.v.ranking=old_rank
    for x in rows:
        if x['code'] in WATCH: x['watch']=True
    return rows,report,members

def archive():
    p=Path('site/data.json'); h=Path('site/signals_v18.json')
    data=json.loads(p.read_text()); report=next((r for r in data['reports'] if r['kind']=='stock'),{})
    old=json.loads(h.read_text()) if h.exists() else {'days':{}}
    if report.get('status')=='updated' and report.get('market_date'):
        day=report['market_date']; fields=('code','name','signal','status','origin','buy_date','trigger','confirm_price','confirm_time','price','level','confirm_cost','watch')
        old['days'][day]=[ {k:r.get(k) for k in fields} for r in data['rows'] if r.get('algorithm')=='1.8']
    old['days']=dict(sorted(old['days'].items())[-120:]); h.write_text(json.dumps(old,ensure_ascii=False),encoding='utf-8')
    data['rows']=[r for r in data['rows'] if r.get('kind')=='stock']; data['reports']=[r for r in data['reports'] if r.get('kind')=='stock']; p.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':
    base.confirm=confirm; base.v.group=lambda k:stock_group(); base.v.main()
    if base.r.MODE!='probe': archive()
