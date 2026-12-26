"""Experimental exits; daily close evidence, following session open execution."""
import pandas as pd
from engine_v20 import structures
STRATEGIES=('5d','10d','20d','invalid','sell1','sell2','sell3','combined')
def sell_evidence(g):
    st=structures(g); p=st['stable']; c=float(g.close.iloc[-1]); out=set()
    dif=g.close.ewm(span=12,adjust=False).mean()-g.close.ewm(span=26,adjust=False).mean()
    for a,b,h in zip(p,p[1:],p[2:]):
        if [x['t'] for x in (a,b,h)]!=['H','L','H']: continue
        if h['known']!=len(g)-1: continue
        if h['price']>a['price'] and dif.iloc[h['i']]<dif.iloc[a['i']]: out.add('sell1')
        if h['price']<a['price']: out.add('sell2')
    for z in st['zones']:
        for j in range(max(z['known'],z['end']+1,1),len(g)-1):
            if g.close.iloc[j]<z['zd']<=g.close.iloc[j-1]:
                for h in p:
                    if h['t']=='H' and h['i']>j and h['known']==len(g)-1 and g.high.iloc[j+1:h['known']+1].max()<z['zd']: out.add('sell3')
                break
    return out

def simulate(d,track,calendar,fee=.001,slip=.001):
    d=d.sort_values('date').reset_index(drop=True); dates=list(d.date.dt.strftime('%Y-%m-%d')); signal=track['confirm_time'][:10]; cal=list(calendar)
    if signal not in cal: return {}
    future=cal[cal.index(signal)+1:]; out={k:dict(status='pending') for k in STRATEGIES}
    if not future or future[0] not in dates: return out
    i=dates.index(future[0]); entry=float(d.open.iloc[i])*(1+slip); pending={}; end=min(i+21,len(d)); peak=entry; draw=0
    for j in range(i,end):
        if dates[j]!=future[j-i]: break
        if j>i:
            for k in list(pending):
                reason,at,dd=pending.pop(k); exit=float(d.open.iloc[j])*(1-slip); out[k]=dict(status='closed',entry_date=dates[i],exit_date=dates[j],signal_date=at,reason=reason,entry=entry,exit=exit,days=j-i,net=100*(exit*(1-fee)/(entry*(1+fee))-1),drawdown=dd)
        peak=max(peak,float(d.close.iloc[j])); draw=min(draw,100*(float(d.close.iloc[j])/peak-1)); flags=sell_evidence(d.iloc[:j+1].tail(250).reset_index(drop=True));
        if float(d.low.iloc[j])<=track['invalid']: flags.add('invalid')
        for k in STRATEGIES:
            if out[k]['status']=='closed' or k in pending: continue
            hold=j-i+1; hit=(k==str(hold)+'d') or k in flags or (k=='combined' and bool(flags))
            if hit or hold==20: pending[k]=(k if hit and k!='combined' else '+'.join(sorted(flags)) if hit else 'time_cap',dates[j],draw)
    return out
