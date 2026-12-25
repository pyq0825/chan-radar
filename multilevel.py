import pandas as pd
import numpy as np
SLOTS={'10:00','10:30','11:00','11:30','13:30','14:00','14:30','15:00'}

def aggregate(m):
    m=m.copy(); m['date']=m.time.dt.normalize(); rows=[]
    for date,g in m.groupby('date'):
        g=g.sort_values('time')
        if len(g)!=8 or set(g.time.dt.strftime('%H:%M'))!=SLOTS: continue
        rows.append(dict(date=date,open=g.open.iloc[0],high=g.high.max(),low=g.low.min(),close=g.close.iloc[-1],volume=g.volume.sum()))
    return pd.DataFrame(rows,columns=['date','open','high','low','close','volume'])

def pivots(d):
    out=[]
    for i in range(1,len(d)-1):
        a,b,c=d.iloc[i-1],d.iloc[i],d.iloc[i+1]
        hi=b.high>max(a.high,c.high) and b.low>max(a.low,c.low)
        lo=b.low<min(a.low,c.low) and b.high<min(a.high,c.high)
        if not (hi or lo): continue
        t='H' if hi else 'L'; p=float(b.high if hi else b.low)
        if out and out[-1][1]==t:
            if (t=='H' and p>out[-1][2]) or (t=='L' and p<out[-1][2]): out[-1]=(i,t,p)
        elif not out or i-out[-1][0]>=4: out.append((i,t,p))
    return out

def setups(d):
    # Use confirmed pivots only; last pivot's confirmation is next completed day.
    d=d.reset_index(drop=True); n=len(d); ps=pivots(d); ans=[]
    dif=d.close.ewm(span=12,adjust=False).mean()-d.close.ewm(span=26,adjust=False).mean()
    for j in range(len(ps)-2):
        a,b,c=ps[j:j+3]
        if (a[1],b[1],c[1])!=('L','H','L') or not (c[2]<a[2] and dif.iloc[c[0]]>dif.iloc[a[0]]): continue
        if j+3>=len(ps): continue
        h=ps[j+3]
        if h[1]!='H' or h[2]/c[2]<1.05: continue
        start=h[0]+1
        if not 2<=n-start<=20: continue
        g=d.iloc[start:]; k=int(g.low.idxmin()); low=float(d.low.iloc[k]); price=float(d.close.iloc[-1])
        if low<=c[2] or n-1-k>2 or price/low>1.05: continue
        if j+5<len(ps): continue
        ans.append(dict(signal='二买',anchor=str(d.date.iloc[c[0]].date()),start=str(d.date.iloc[start].date()),ready=str(d.date.iloc[h[0]+1].date()),invalid=c[2],lower=None,upper=None,pivot_date=str(d.date.iloc[k].date())))
    for j in range(len(ps)-3):
        p=ps[j:j+4]; ranges=[sorted([p[i][2],p[i+1][2]]) for i in range(3)]
        lower=max(x[0] for x in ranges); upper=min(x[1] for x in ranges)
        if upper<=lower: continue
        begin=p[-1][0]+1
        for b in range(begin,n-1):
            if not (d.close.iloc[b]>upper and d.close.iloc[b-1]<=upper): continue
            if n-1-b>15: break
            g=d.iloc[b+1:]; k=int(g.low.idxmin()); low=float(d.low.iloc[k]); price=float(d.close.iloc[-1])
            if low>upper and low<=upper*1.05 and n-1-k<=2 and price<=low*1.05:
                ans.append(dict(signal='三买',anchor=str(d.date.iloc[p[0][0]].date()),start=str(d.date.iloc[b+1].date()),ready=str(d.date.iloc[b].date()),invalid=upper,lower=lower,upper=upper,pivot_date=str(d.date.iloc[k].date())))
            break
    # Most recent setup of each type, deterministic.
    return list({x['signal']:x for x in sorted(ans,key=lambda x:x['start'])}.values())

def confirm(s,m,d,raw):
    # No use of future bars for the local bottom or breakout. Daily setup is known
    # at the close of ready date; confirmation cannot be earlier than that.
    g=m[m.time.dt.normalize()>=pd.Timestamp(s['start'])].reset_index(drop=True)
    if len(g)<2: return None
    price=float(g.close.iloc[-1]); low_idx=0; trigger=None; conf=None; base=None
    for i in range(len(g)):
        if float(g.low.iloc[i])<=s['invalid']: return None
        if g.low.iloc[i]<g.low.iloc[low_idx]: low_idx=i; trigger=None; conf=None; base=None
        if conf is None and i>=2 and i==low_idx+1 and low_idx>=1:
            a,b,c=g.iloc[i-2],g.iloc[i-1],g.iloc[i]
            if b.low<min(a.low,c.low) and b.high<min(a.high,c.high):
                trigger=float(max(a.high,b.high,c.high)); base=low_idx
        if conf is None and trigger is not None and i>base+1 and g.close.iloc[i]>trigger and g.time.iloc[i]>=pd.Timestamp(s['ready'])+pd.Timedelta(hours=15): conf=i
    k=base if base is not None else low_idx; origin=float(g.low.iloc[k]); age=len(g)-1-conf if conf is not None else None
    delta=(price/origin-1)*100; cp=float(g.close.iloc[conf]) if conf is not None else None; cdelta=(price/cp-1)*100 if cp else None
    risk=(1-s['invalid']/price)*100
    days=int((d.date>=g.time.iloc[k].normalize()).sum())
    # Opposite structural conclusion or materially different extrema in relevant interval.
    raw_seg=raw[raw.date>=pd.Timestamp(s['start'])]; conflict=raw_seg.empty or float(raw_seg.low.min())<=s['invalid']
    status='刚刚确认' if conf is not None else ('即将确认' if trigger is not None else '形成中')
    if conflict: status='数据差异待确认'
    elif delta>5 or (cdelta is not None and cdelta>3) or risk>10: status='已远离买点'
    elif days>3 or (age is not None and age>16): status='已确认' if conf is not None else '历史候选'
    score=25+(25 if conf is not None else 15 if trigger is not None else 5)+max(0,20-4*delta)+max(0,15-5*(days-1))+max(0,5-risk/2)
    return dict(s,status=status,price=price,origin=origin,buy_date=str(g.time.iloc[k]),confirm_time=str(g.time.iloc[conf]) if conf is not None else None,confirm_price=cp,change=round(delta,2),confirm_change=round(cdelta,2) if cdelta is not None else None,age=age,distance=round(risk,2),score=round(score,1),time=str(g.time.iloc[-1]),verification='日线+30分钟近似确认' if conf is not None and not conflict else '未确认',trigger=trigger)
