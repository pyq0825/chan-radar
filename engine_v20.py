"""Experimental Chan-style structures. No claim of strict recursive Chan theory."""
import pandas as pd

def merge_bars(d):
    out=[]; direction=0
    for i,(h,l) in enumerate(zip(d.high,d.low)):
        h,l=float(h),float(l); x=dict(h=h,l=l,start=i,end=i,hi_i=i,lo_i=i)
        if not out: out.append(x); continue
        a=out[-1]
        contained=(h<=a['h'] and l>=a['l']) or (h>=a['h'] and l<=a['l'])
        if contained:
            # Until direction is established, do not invent a trend: retain union.
            if direction==0: nh,nl=max(h,a['h']),min(l,a['l'])
            elif direction>0: nh,nl=max(h,a['h']),max(l,a['l'])
            else: nh,nl=min(h,a['h']),min(l,a['l'])
            a.update(h=nh,l=nl,end=i,hi_i=i if nh==h else a['hi_i'],lo_i=i if nl==l else a['lo_i'])
        else:
            direction=1 if h>a['h'] else -1; out.append(x)
    return out

def structures(d):
    bars=merge_bars(d); f=[]; p=[]
    # Right neighbour must itself be closed by a subsequent non-contained bar.
    for i in range(1,len(bars)-2):
        a,b,c=bars[i-1:i+2]
        hi=b['h']>max(a['h'],c['h']) and b['l']>max(a['l'],c['l'])
        lo=b['h']<min(a['h'],c['h']) and b['l']<min(a['l'],c['l'])
        if not (hi or lo): continue
        x=dict(j=i,i=b['hi_i'] if hi else b['lo_i'],t='H' if hi else 'L',price=b['h'] if hi else b['l'],known=bars[i+2]['start'])
        f.append(x)
        if p and p[-1]['t']==x['t']:
            if (hi and x['price']>p[-1]['price']) or (lo and x['price']<p[-1]['price']): p[-1]=x
        elif not p or (i-p[-1]['j']>=4 and ((hi and x['price']>p[-1]['price']) or (lo and x['price']<p[-1]['price']))): p.append(x)
    # The last endpoint may still extend. Do not use it as a finished pen endpoint.
    stable=[dict(x,known=p[i+1]['known']) for i,x in enumerate(p[:-1])]; zones=[]; segments=[]
    for j in range(len(stable)-3):
        q=stable[j:j+4]; ranges=[sorted((a['price'],b['price'])) for a,b in zip(q,q[1:])]; zd=max(r[0] for r in ranges); zg=min(r[1] for r in ranges)
        if zg>zd:
            if zones and zones[-1]['end']>=q[0]['i'] and all(r[0]<=zones[-1]['zg'] and r[1]>=zones[-1]['zd'] for r in ranges): zones[-1]['end']=q[-1]['i']; zones[-1]['known']=max(zones[-1]['known'],q[-1]['known'])
            else: zones.append(dict(start=q[0]['i'],end=q[-1]['i'],known=q[-1]['known'],zd=zd,zg=zg))
        # Three-pen directional approximation, not characteristic-sequence segments.
        if q[0]['t']=='L' and q[2]['price']>q[0]['price'] and q[3]['price']>q[1]['price'] or q[0]['t']=='H' and q[2]['price']<q[0]['price'] and q[3]['price']<q[1]['price']:
            segments.append(dict(start=q[0]['i'],end=q[-1]['i'],direction='up' if q[0]['t']=='L' else 'down'))
    return dict(merged=bars,fractals=f,pivots=p,stable=stable,zones=zones,segments=segments)

def setups(d,st=None):
    d=d.reset_index(drop=True); st=st or structures(d); p=st['stable']; n=len(d); ans=[]; first=[]
    dif=d.close.ewm(span=12,adjust=False).mean()-d.close.ewm(span=26,adjust=False).mean()
    date=lambda i:str(d.date.iloc[i].date())
    for j in range(len(p)-3):
        a,h,c,r=p[j:j+4]
        if [x['t'] for x in (a,h,c,r)]!=['L','H','L','H']: continue
        if c['price']>=a['price'] or dif.iloc[c['i']]<=dif.iloc[a['i']]: continue
        first.append(c)
        if r['price']/c['price']<1.05: continue
        start=r['i']+1
        if not 2<=n-start<=20: continue
        g=d.iloc[start:]; k=int(g.low.idxmin()); low=float(d.low.iloc[k])
        if low<=c['price'] or n-1-k>2 or d.close.iloc[-1]/low>1.05: continue
        ans.append(dict(signal='二买',anchor=date(c['i']),start=date(start),ready=date(r['known']),invalid=c['price'],lower=None,upper=None,pivot_date=date(k)))
    for z in st['zones']:
        upper=z['zg']; begin=max(z['end']+1,z['known']);
        for j in range(begin,n-1):
            if not (d.close.iloc[j]>upper and d.close.iloc[j-1]<=upper): continue
            if n-1-j>15: break
            g=d.iloc[j+1:]; k=int(g.low.idxmin()); low=float(d.low.iloc[k])
            if upper<low<=upper*1.05 and n-1-k<=2 and d.close.iloc[-1]/low<=1.05:
                ans.append(dict(signal='三买',anchor=date(z['start']),start=date(j+1),ready=date(j),invalid=upper,lower=z['zd'],upper=upper,pivot_date=date(k),zone_start=date(z['start']),zone_end=date(z['end'])))
            break
    return list({x['signal']:x for x in sorted(ans,key=lambda x:x['start'])}.values()),first
