import pandas as pd
from engine_v20 import structures

PROFILES={
 'reference':dict(limit=40,cost=5,mode='any',tol=False,match=False,seed=False),
 'quality':dict(limit=40,cost=5,mode='any',tol=True,match=False,seed=False),
 'baseline':dict(limit=40,cost=5,mode='any',tol=True,match=True,seed=True),
 'short16':dict(limit=16,cost=5,mode='any',tol=True,match=True,seed=True),
 'short24':dict(limit=24,cost=5,mode='any',tol=True,match=True,seed=True),
 'cost3':dict(limit=40,cost=3,mode='any',tol=True,match=True,seed=True),
 'cost8':dict(limit=40,cost=8,mode='any',tol=True,match=True,seed=True),
 'dif':dict(limit=40,cost=5,mode='dif',tol=True,match=True,seed=True),
 'area':dict(limit=40,cost=5,mode='area',tol=True,match=True,seed=True),
 'peak':dict(limit=40,cost=5,mode='peak',tol=True,match=True,seed=True),
}
TERMINAL={'invalid','expired','cost_high','far','data_gap','data_conflict'}

def quality(cmp,profile,anchor=None):
    delta=(cmp.close_raw-cmp.close_syn).abs(); rel=delta/cmp.close_raw*100
    if not profile['tol']: return not bool((delta>.01+1e-9).any())
    if (rel>.3+1e-9).any(): return False
    if anchor is not None and ((cmp.date>=pd.Timestamp(anchor)) & (rel>.1+1e-9)).any(): return False
    return True

def momentum(g,t,p):
    st=structures(g); piv=st['pivots']; legs=[]
    dif=g.close.ewm(span=12,adjust=False).mean()-g.close.ewm(span=26,adjust=False).mean(); hist=2*(dif-dif.ewm(span=9,adjust=False).mean())
    for a,z in zip(piv,piv[1:]):
        if a['t']=='H' and z['t']=='L':
            q=hist.iloc[a['i']:z['i']+1].clip(upper=0)
            legs.append((a,z,dict(dif=float(dif.iloc[a['i']:z['i']+1].min()),area=float(-q.sum()),peak=float(-q.min()))))
    if len(legs)<2: return None,'insufficient_down_legs'
    a,z,new=legs[-1]; _,last,old=legs[-2]
    if p['match']:
        # Match raw low to the entire merged bottom bar, not its synthetic price.
        mb=st['merged'][z['j']]; raw=g.iloc[mb['start']:mb['end']+1]; i=int(raw.low.idxmin()); match=abs(float(raw.low.min())-t['origin'])<1e-6 and str(g.time.iloc[i])==t['buy_date']
    else: match=abs(z['price']-t['origin'])<1e-6
    if not match: return None,'bottom_mismatch'
    if str(g.time.iloc[z['i']])<t['start']: return None,'before_setup'
    flags=dict(dif=z['price']<last['price'] and new['dif']>old['dif'],area=old['area']>0 and new['area']<old['area'],peak=old['peak']>0 and new['peak']<old['peak'])
    if not (any(flags.values()) if p['mode']=='any' else flags[p['mode']]): return None,'momentum_not_weaker'
    trigger=float(g.high.iloc[max(0,z['i']-1):z['known']+1].max())
    return dict(flags=flags,old=old,new=new,trigger=trigger,major=max(trigger,float(a['price'])),known=str(g.time.iloc[z['known']])),'pass'

def update(t,g,p,seed=False):
    if t['status'] in TERMINAL: return
    bar=g.iloc[-1]; ts=str(bar.time); price=float(bar.close); low=float(bar.low)
    if not seed: t['bars']+=1
    if low<=t['invalid']: t.update(status='invalid',invalid_time=ts); return
    if t.get('confirm_time'):
        if price>t['major']: t['level']=3
        return
    if t['bars']>p['limit']: t['status']='expired'; return
    if low<t['origin']:
        t.update(origin=low,buy_date=ts,trigger=None,major=None,cost=None,level=0,status='forming',evidence=None,level1_time=None)
    if t['trigger'] is None:
        ev,reason=momentum(g,t,p); t['checks'][reason]=t['checks'].get(reason,0)+1
        if ev:
            t.update(trigger=ev['trigger'],major=ev['major'],evidence=ev,level=1,status='waiting',level1_time=ts,cost=100*(ev['trigger']/t['origin']-1))
            if t['cost']>p['cost']+1e-9: t['status']='cost_high'; return
    # Never backdate confirmation to before registration; seed only records evidence.
    if not seed and t['trigger'] is not None and ts>t['level1_time'] and price>t['trigger']:
        if price/t['origin']>1.05+1e-9 or 1-t['invalid']/price>.1+1e-9: t['status']='far'; return
        t.update(status='confirmed',level=3 if price>t['major'] else 2,confirm_time=ts,confirm_price=price)
