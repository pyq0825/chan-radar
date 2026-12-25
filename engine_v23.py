"""Three separate, experimental structural confirmation routes."""
from engine_v20 import structures
from engine_v22 import TERMINAL

PROFILES={k:dict(limit=40,cost=5,tol=True,match=True,seed=True,mode=k) for k in ('A','B','C')}

def evidence(g,t,mode):
    st=structures(g); p=st['pivots']; origin=t['origin']; ts=t['buy_date']; times=[str(x) for x in g.time]
    if mode=='C':
        z=[z for z in st['zones'] if times[z['start']]>=ts and z['zd']>t['invalid'] and z['zd']>=origin]
        if not z:return None,'no_post_low_zone'
        z=z[-1]; return dict(bottom=z['zd'],bottom_time=times[z['start']],trigger=z['zg'],known=times[z['known']],zone_start=times[z['start']],zone_end=times[z['end']]),'pass'
    legs=[(a,z) for a,z in zip(p,p[1:]) if a['t']=='H' and z['t']=='L']
    if mode=='B':
        if len(p)<3:return None,'no_higher_low'
        a,h,z=p[-3:]
        if [x['t'] for x in (a,h,z)]!=['L','H','L']:return None,'no_higher_low'
        # The first bottom must encompass the actual original low.
        mb=st['merged'][a['j']]; raw=g.iloc[mb['start']:mb['end']+1]
        if not (times[mb['start']]<=ts<=times[mb['end']] and abs(float(raw.low.min())-origin)<1e-6 and z['price']>origin and z['price']>a['price']):return None,'no_higher_low'
        return dict(bottom=z['price'],bottom_time=times[z['i']],trigger=h['price'],known=times[z['known']]),'pass'
    if len(legs)<2:return None,'insufficient_down_legs'
    a,z=legs[-1]; u,l=legs[-2]
    if times[z['i']]<ts or z['price']<origin:return None,'bottom_before_origin'
    dif=g.close.ewm(span=12,adjust=False).mean()-g.close.ewm(span=26,adjust=False).mean(); hist=2*(dif-dif.ewm(span=9,adjust=False).mean())
    def power(a,z):
        q=hist.iloc[a['i']:z['i']+1].clip(upper=0);return float(dif.iloc[a['i']:z['i']+1].min()),float(-q.sum()),float(-q.min())
    x,y=power(u,l),power(a,z); flags=dict(dif=z['price']<l['price'] and y[0]>x[0],area=x[1]>0 and y[1]<x[1],peak=x[2]>0 and y[2]<x[2])
    if not any(flags.values()):return None,'momentum_not_weaker'
    trigger=float(g.high.iloc[max(0,z['i']-1):z['known']+1].max())
    return dict(bottom=z['price'],bottom_time=times[z['i']],trigger=trigger,known=times[z['known']],flags=flags),'pass'

def update(t,g,p,seed=False):
    if t['status'] in TERMINAL:return
    bar=g.iloc[-1]; ts=str(bar.time); price=float(bar.close); low=float(bar.low); t.setdefault('lifecycle',[])
    def log(state):
        t['lifecycle'].append(dict(time=ts,state=state,origin=t['origin'],trigger=t.get('trigger')))
    if not seed:t['bars']+=1
    if low<=t['invalid']:t.update(status='invalid',invalid_time=ts);log('invalid');return
    if t.get('confirm_time'):return
    if not seed and t['bars']>p['limit']:t['status']='expired';log('expired');return
    if low<t['origin']:
        t.update(origin=low,buy_date=ts,trigger=None,major=None,cost=None,level=0,status='forming',evidence=None,level1_time=None,structure_bottom=None);log('reset')
    # Frozen trigger is withdrawn if its supporting higher low or zone fails.
    if t.get('trigger') is not None and low<t.get('structure_bottom',t['origin']):
        t.update(trigger=None,major=None,cost=None,level=0,status='forming',evidence=None,level1_time=None,structure_bottom=None);log('structure_reset')
    if t.get('trigger') is None:
        ev,why=evidence(g,t,p['mode']);t['checks'][why]=t['checks'].get(why,0)+1
        if ev:
            t.update(evidence=ev,trigger=ev['trigger'],structure_bottom=ev['bottom'],level=1,status='waiting',level1_time=ts,cost=100*(ev['trigger']/t['origin']-1));log('waiting')
            if t['cost']>p['cost']+1e-9:t['status']='cost_high';log('cost_high');return
    if not seed and t.get('trigger') is not None and ts>t['level1_time'] and price>t['trigger']:
        if price/t['origin']>1.05+1e-9 or 1-t['invalid']/price>.1+1e-9:t['status']='far';log('far');return
        t.update(status='confirmed',level=2,confirm_time=ts,confirm_price=price);log('confirmed')
