import json
from pathlib import Path
from datetime import datetime

def stamp(t,daily=False):
    d=datetime.fromisoformat(str(t))
    return d.replace(hour=15,minute=0,second=0) if daily else d

def divergence(bars):
    out=[];piv=[];hist=[];fast=slow=bars[0][4] if bars else 0;dea=0
    for i,b in enumerate(bars):
        c=b[4];fast+=(c-fast)*2/13;slow+=(c-slow)*2/27;dif=fast-slow;dea+=(dif-dea)*2/10;hist.append(2*(dif-dea))
        if i<2:continue
        j=i-1;a,p,z=bars[i-2:i+1];h=p[2]>max(a[2],z[2]);l=p[3]<min(a[3],z[3])
        if h==l:continue
        typ='H' if h else 'L';price=p[2] if h else p[3]
        if piv and piv[-1][1]==typ:
            if (price-piv[-1][2])*(1 if h else -1)<=0:continue
            piv.pop()
        if piv and j-piv[-1][0]<3:continue
        piv.append((j,typ,price))
        if len(piv)<4 or i<35:continue
        u,v,w,x=piv[-4:];sign=1 if h else -1
        prev=sum(max(0,sign*k) for k in hist[u[0]:v[0]+1]);curr=sum(max(0,sign*k) for k in hist[w[0]:x[0]+1])
        if sign*(x[2]-v[2])>0 and prev>0 and curr<prev:
            out.append(dict(kind='TD' if h else 'BD',pivot=p[0],observed=b[0],price=price,prior_area=prev,area=curr,status='forming'))
    return out

def dedup(events,bars):
    # Display dedup only: a new recovery above the boundary permits another S3 episode.
    result=[];last={}
    for e in sorted(events,key=lambda x:x['observed']):
        k=(e['kind'],e.get('evidence',{}).get('zd'))
        old=last.get(k)
        if e['kind']=='S3' and old and k[1] is not None:
            recovery=any(old['observed']<b[0]<=e['observed'] and b[4]>=k[1] for b in bars)
            if not recovery and old['status']=='confirmed':continue
        result.append(e);last[k]=e
    return result

def joint(day,minute):
    out=[]
    for a in day:
        if a['status']!='confirmed':continue
        start=stamp(a['observed'],True);end=stamp(a['resolution'],True)
        matches=[b for b in minute if b['status']=='confirmed' and b['kind']==a['kind'] and start<=stamp(b['observed'])<=stamp(b['resolution'])<=end]
        if matches:out.append(dict(kind=a['kind'],daily=a['resolution'],minute=matches[-1]['resolution'],available=end.isoformat(sep=' ')))
    return out

def publish():
    from engine_v28 import analyze
    p=Path('site');d=json.loads((p/'radar_v271.json').read_text());out={}
    names={str(x['code']):x.get('name','') for x in d.get('stocks',[])}
    for c,charts in d['charts'].items():
        periods={}
        for f,ch in charts.items():
            bars=ch.get('bars',[])
            if not bars:continue
            a=analyze(bars);a['events']=dedup(a['events'],bars);a['divergence']=divergence(bars);a['chart']=ch;periods[f]=a
        out[c]=dict(name=names.get(c,''),periods=periods,buys=[r for r in d['rows'] if r['code']==c],joint=joint(periods.get('d',{}).get('events',[]),periods.get('30',{}).get('events',[])))
    (p/'radar_v281.json').write_text(json.dumps(dict(market_date=d.get('market_date'),stocks=out),ensure_ascii=False,allow_nan=False),encoding='utf-8')
if __name__=='__main__':
    import radar_v271
    radar_v271.run();publish()
