"""Experimental minute confirmation with causal prefix and persistent candidate state."""
import pandas as pd
from engine_v20 import structures

TERMINAL={'invalid','expired','cost_high','far','data_gap'}

def evidence(g,st,origin):
    # Compare two completed down legs, ending at the latest observed pullback low.
    p=st['pivots']; legs=[]
    dif=g.close.ewm(span=12,adjust=False).mean()-g.close.ewm(span=26,adjust=False).mean()
    hist=2*(dif-dif.ewm(span=9,adjust=False).mean())
    for a,z in zip(p,p[1:]):
        if a['t']=='H' and z['t']=='L':
            q=hist.iloc[a['i']:z['i']+1].clip(upper=0)
            legs.append((a,z,dict(dif=float(dif.iloc[a['i']:z['i']+1].min()),area=float(-q.sum()),peak=float(-q.min()),drop=100*(1-z['price']/a['price']),length=z['i']-a['i'])))
    if len(legs)<2: return None
    a,z,new=legs[-1]; _,prev,old=legs[-2]
    if abs(z['price']-origin)>1e-6: return None
    flags=dict(dif=z['price']<prev['price'] and new['dif']>old['dif'],area=old['area']>0 and new['area']<old['area'],peak=old['peak']>0 and new['peak']<old['peak'])
    # OR of independently logged momentum proxies, not proof of Chan divergence.
    if not any(flags.values()): return None
    local=float(g.high.iloc[max(0,z['i']-1):z['known']+1].max())
    major=max(local,float(a['price']))
    return dict(flags=flags,old=old,new=new,trigger=local,major=major,bottom=str(g.time.iloc[z['i']]),known=str(g.time.iloc[z['known']]))

def step(t,bar,g,limit=40,cost_limit=5):
    if t['status'] in TERMINAL: return
    ts=str(bar.time); price=float(bar.close); low=float(bar.low); t['last']=ts; t['bars']+=1
    if low<=t['invalid']:
        t['status']='invalid'; t['invalid_time']=ts; return
    if t.get('confirm_time'):
        if t.get('major') is not None and price>t['major']: t['level']=3
        return
    if t['bars']>limit: t['status']='expired'; return
    if low<t['origin']:
        t.update(origin=low,buy_date=ts,level=0,trigger=None,major=None,evidence=None,level1_time=None,status='forming')
    if t.get('trigger') is None:
        st=structures(g); ev=evidence(g,st,t['origin'])
        if ev and ev['bottom']>=t['start']:
            t.update(evidence=ev,trigger=ev['trigger'],major=ev['major'],level=1,level1_time=ts,status='waiting')
            t['cost']=100*(t['trigger']/t['origin']-1)
            if t['cost']>cost_limit+1e-9: t['status']='cost_high'; return
    if t.get('trigger') is not None and ts>t['level1_time'] and price>t['trigger']:
        if price/t['origin']>1.05+1e-9 or (1-t['invalid']/price)>0.10+1e-9:
            t['status']='far'; return
        t.update(level=3 if price>t['major'] else 2,status='confirmed',confirm_time=ts,confirm_price=price)

def register(s,m,day):
    g=m[m.time>=pd.Timestamp(s['start'])]
    if g.empty or float(g.low.min())<=s['invalid']: return None
    q=g.loc[g.low.idxmin()]
    return dict(signal=s['signal'],anchor=s['anchor'],start=s['start'],observed=str(day.date()),invalid=float(s['invalid']),origin=float(q.low),buy_date=str(q.time),status='forming',level=0,bars=0,trigger=None,major=None,cost=None,confirm_time=None)
