import pandas as pd

def normalize(df):
    d=df.rename(columns={'日期':'time','时间':'time','开盘':'open','最高':'high','最低':'low','收盘':'close','成交量':'volume'}).copy()
    d['time']=pd.to_datetime(d['time'],errors='coerce')
    for k in ['open','high','low','close','volume']: d[k]=pd.to_numeric(d[k],errors='coerce')
    d=d.dropna(subset=['time','open','high','low','close','volume']).sort_values('time').drop_duplicates('time')
    return d[(d.low>0)&(d.high>=d[['open','close','low']].max(axis=1))&(d.low<=d[['open','close']].min(axis=1))&(d.volume>0)].reset_index(drop=True)

def scan(d,tolerance=.03,window=12):
    if len(d)<45: return []
    h,l,c,v=[d[k] for k in ['high','low','close','volume']]; n=len(d)-1
    dif=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean(); mac=2*(dif-dif.ewm(span=9,adjust=False).mean())
    pts=[]
    for i in range(1,n):
        top=h[i]>max(h[i-1],h[i+1]) and l[i]>max(l[i-1],l[i+1]); bot=l[i]<min(l[i-1],l[i+1]) and h[i]<min(h[i-1],h[i+1])
        if not(top or bot): continue
        p=(i,1 if top else -1,float(h[i] if top else l[i]))
        if pts and pts[-1][1]==p[1]:
            if p[1]*(p[2]-pts[-1][2])>0: pts[-1]=p
        elif not pts or i-pts[-1][0]>=4: pts.append(p)
    out=[]
    def add(kind,state,i,lo,hi,invalid,why):
        if invalid<=0 or c[n]<=0:return
        risk=(c[n]-invalid)/c[n]*100
        if risk<0:return
        score=(60 if state=='结构候选' else 35)+ (15 if mac[n]>mac[n-1] else 0)+(10 if c[n]>c.rolling(30).mean()[n] else 0)+(10 if v[n]<v.rolling(5).mean()[n] else 0)+max(0,5-min(5,risk))
        out.append(dict(signal=kind,status=state,price=round(c[n],3),lower=lo,upper=hi,invalid=round(invalid,3),distance=round(risk,2),score=round(score,1),time=str(d.time[n]),pivot=str(d.time[i]),reason=why))
    # Second-buy proxy: lower trough with weaker negative DIF, rebound, higher trough.
    if len(pts)>=4:
        a,b,e,f=pts[-4:]
        if [x[1] for x in (a,b,e,f)]==[1,-1,1,-1] and len(pts)>=5:
            old=pts[-5]
            if old[1]==-1 and b[2]<old[2] and dif[b[0]]>dif[old[0]] and dif[b[0]]<0 and f[2]>b[2] and n-f[0]<=window and l.iloc[f[0]:].min()>=f[2]:
                add('二买','结构候选',f[0],None,None,b[2],'前低背离代理、反弹后首次较高底分型')
        if [x[1] for x in (a,b,e,f)]==[-1,1,-1,1] and e[2]<a[2] and dif[e[0]]>dif[a[0]] and dif[e[0]]<0 and n-f[0]<=window and l.iloc[f[0]+1:].min()>e[2] and c[n]<f[2]:
            add('二买','等待回调确认',f[0],None,None,e[2],'背离代理后反弹，尚未确认回调底')
    # Three consecutive alternating swing intervals define proxy overlap; freeze boundary.
    for j in range(len(pts)-4,max(-1,len(pts)-12),-1):
        if j<0:break
        four=pts[j:j+4]; ranges=[sorted((a[2],b[2])) for a,b in zip(four,four[1:])]; lo=max(r[0] for r in ranges); hi=min(r[1] for r in ranges)
        if hi<=lo:continue
        start=four[-1][0]+1
        breaks=[i for i in range(start+1,n+1) if c[i]>hi and c[i-1]<=hi]
        if not breaks:continue
        k=breaks[0]
        if n-k>window or k>=n or l.iloc[k+1:].min()<=hi:continue
        near=[p for p in pts if p[1]==-1 and p[0]>k][:1]
        near=[p for p in near if p[2]<=hi*(1+tolerance)]
        if near and n-near[0][0]<=window and l.iloc[near[0][0]:].min()>=near[0][2]:
            add('三买','结构候选',near[0][0],round(lo,3),round(hi,3),hi,'三摆动重叠区突破，首次回踩底分型未回区')
            break
        if l.iloc[k+1:].min()<=hi*(1+tolerance):
            add('三买','等待回调确认',k,round(lo,3),round(hi,3),hi,'突破后接近上沿，等待底分型')
            break
    return out
