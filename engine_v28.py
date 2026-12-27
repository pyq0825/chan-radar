"""Causal OHLC research proxies; not strict recursive Chan theory."""
import math

def analyze(bars):
    if len(bars)<35:return {'trend':'insufficient','events':[],'zone':None}
    piv=[];events=[];pending=[];zone=None;broken=None;first=None;dif=dea=0.;fast=slow=bars[0][4];hist=[]
    for i,b in enumerate(bars):
        t,o,h,l,c,v=b[:6];fast+=(c-fast)*2/13;slow+=(c-slow)*2/27;dif=fast-slow;dea+=(dif-dea)*2/10;hist.append(2*(dif-dea))
        if i<2:continue
        j=i-1;a,p,z=bars[i-2:i+1];top=p[2]>max(a[2],z[2]);bottom=p[3]<min(a[3],z[3]);
        if top!=bottom:
            typ='H' if top else 'L';price=p[2] if top else p[3];q=(j,typ,price)
            if piv and piv[-1][1]==typ:
                if (price-piv[-1][2])*(1 if top else -1)>0:piv[-1]=q
                else:q=None
            elif not piv or j-piv[-1][0]>=3:piv.append(q)
            else:q=None
            if q and len(piv)>=4 and i>=34:
                pp=piv[-4:];lo=max(min(x[2],y[2]) for x,y in zip(pp,pp[1:]));hi=min(max(x[2],y[2]) for x,y in zip(pp,pp[1:]))
                if lo<hi and broken is None:zone={'zd':lo,'zg':hi,'observed':t}
                if top:
                    old=[x for x in piv[:-1] if x[1]=='H'];prev=old[-1] if old else None
                    if prev and len(piv)>=5:
                        lows=[x for x in piv[:-1] if x[1]=='L'];start=lows[-1][0];prior=lows[-2][0] if len(lows)>1 else 0
                        area=sum(max(0,x) for x in hist[start:j+1]);oldarea=sum(max(0,x) for x in hist[prior:prev[0]+1]);
                        if price>prev[2] and oldarea>0 and area<oldarea and lows[-1][2]>lows[-2][2]:pending.append(dict(kind='S1',pivot=p[0],observed=t,price=price,trigger=p[3],evidence={'area':area,'prior_area':oldarea}))
                    if first and j>first['index'] and price<first['price'] and not first['s2']:pending.append(dict(kind='S2',pivot=p[0],observed=t,price=price,trigger=p[3],evidence={'s1':first['observed']}));first['s2']=True
                    if broken and j>broken['index'] and price<broken['zd']:pending.append(dict(kind='S3',pivot=p[0],observed=t,price=price,trigger=p[3],evidence={'zd':broken['zd']}));broken=None
        if zone and c<zone['zd'] and broken is None:broken=dict(zone,index=i)
        if broken and c>=broken['zd']:broken=None
        for e in pending[:]:
            if h>e['price']:pending.remove(e);events.append(dict(e,status='invalid',resolution=t))
            elif t!=e['observed'] and c<e['trigger']:
                pending.remove(e);events.append(dict(e,status='confirmed',resolution=t,confirm_price=c))
                if e['kind']=='S1':first=dict(e,index=i,s2=False)
    hs=[x[2] for x in piv if x[1]=='H'];ls=[x[2] for x in piv if x[1]=='L'];trend='range'
    if len(hs)>1 and len(ls)>1:
        if hs[-1]>hs[-2] and ls[-1]>ls[-2]:trend='up'
        elif hs[-1]<hs[-2] and ls[-1]<ls[-2]:trend='down'
    return dict(trend=trend,zone=zone,events=events+[dict(e,status='forming') for e in pending])
