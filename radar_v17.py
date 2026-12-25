import pandas as pd
import radar_v16 as base

def confirm(s,m,d,raw):
    result=base_confirm(s,m,d,raw)
    if result is None: return None
    m=m.sort_values('time').reset_index(drop=True)
    dif=m.close.ewm(span=12,adjust=False).mean()-m.close.ewm(span=26,adjust=False).mean()
    hist=2*(dif-dif.ewm(span=9,adjust=False).mean())
    start=pd.Timestamp(s['start']); ready=pd.Timestamp(s['ready'])+pd.Timedelta(hours=15)
    lows=[]; highs=[]; k=None; trigger=None; conf=None; weakening=False
    for i in range(2,len(m)):
        a,b,c=m.iloc[i-2],m.iloc[i-1],m.iloc[i]; j=i-1
        if c.time>=start and (k is None or c.low<m.low.iloc[k]): k=i; trigger=None; conf=None; weakening=False
        if b.high>max(a.high,c.high) and b.low>max(a.low,c.low): highs.append(j)
        if b.low<min(a.low,c.low) and b.high<min(a.high,c.high):
            if k==j and b.time>=start:
                hs=[h for h in highs if 4<=j-h<=48]
                prev=[l for l in lows if 4<=j-l<=48]
                if hs and prev:
                    l=prev[-1]; weakening=bool((b.low<m.low.iloc[l] and dif.iloc[j]>dif.iloc[l]) or (hist.iloc[j]<0 and hist.iloc[j]>hist.iloc[l]))
                    if weakening: trigger=float(m.high.iloc[hs[-1]])
            lows.append(j)
        if trigger is not None and conf is None and i>k+1 and c.time>=ready and c.close>trigger: conf=i
    if k is None: return result
    price=float(m.close.iloc[-1]); origin=float(m.low.iloc[k]); cp=float(m.close.iloc[conf]) if conf is not None else None
    age=len(m)-1-conf if conf is not None else None; change=(price/origin-1)*100; cc=(price/cp-1)*100 if cp else None
    days=int((d.date>=m.time.iloc[k].normalize()).sum()); status='刚刚确认' if conf is not None else '即将确认' if trigger is not None else '形成中'
    if result['status']=='数据差异待确认': status=result['status']
    elif change>5 or (cc is not None and cc>3) or result['distance']>10: status='已远离买点'
    elif days>3 or (age is not None and age>16): status='已确认' if conf is not None else '历史候选'
    result.update(status=status,origin=origin,buy_date=str(m.time.iloc[k]),trigger=trigger,confirm_time=str(m.time.iloc[conf]) if conf is not None else None,confirm_price=cp,change=round(change,2),confirm_change=round(cc,2) if cc is not None else None,age=age,momentum_weakening=weakening,verification='V1.7近似确认' if conf is not None and status!='数据差异待确认' else '未确认',algorithm='1.7')
    return result
base_confirm=base.confirm
if __name__=='__main__':
    base.confirm=confirm
    old=base.v.group
    base.v.group=lambda k:base.stock_group() if k=='stock' else old(k)
    base.v.main()
