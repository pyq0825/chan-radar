"""Research-only single-factor experiments; existing daily scanner untouched."""
from bisect import bisect_left

def profiles(group='all'):
    out={}
    for mode in 'ABC':
        base=dict(mode=mode,limit=40,cost=5,tol=True,match=True,seed=True,price_tol=0,time_tol=0,zone_overlap=False,zone_low_tol=0)
        out[mode+'0']=base
        if group in ('all','cost'):
            for n in (3,7,10):out[f'{mode}_P{n}']=dict(base,cost=n)
        if group in ('all','time'):
            for n in (24,64,80,120):out[f'{mode}_T{n}']=dict(base,limit=n)
        if group in ('all','structure'):
            if mode=='B':
                for n in (.005,.01):out[f'B_price{n}']=dict(base,price_tol=n)
                for n in (1,2):out[f'B_time{n}']=dict(base,time_tol=n)
            if mode=='C':out['C_overlap']=dict(base,zone_overlap=True);out['C_low05']=dict(base,zone_low_tol=.005);out['C_low1']=dict(base,zone_low_tol=.01)
    return out

def low_match(times,start,end,ts,raw_low,origin,p):
    if p['time_tol']:
        i=bisect_left(times,ts);time_ok=i<len(times) and times[i]==ts and start-p['time_tol']<=i<=end+p['time_tol']
    else:time_ok=times[start]<=ts<=times[end]
    if not time_ok:return 'origin_time_mismatch'
    if abs(raw_low-origin)>max(1e-6,origin*p['price_tol']):return 'origin_price_mismatch'
    return None

def evidence(g,t,p):
    from engine_v23 import evidence as original
    from engine_v20 import structures
    mode=p['mode'];origin=t['origin'];ts=t['buy_date'];times=[str(x) for x in g.time]
    if mode=='A':return original(g,t,mode)
    st=structures(g)
    if mode=='B':
        piv=st['pivots']
        if len(piv)<3 or [x['t'] for x in piv[-3:]]!=['L','H','L']:return None,'no_LHL'
        a,h,z=piv[-3:];mb=st['merged'][a['j']];raw=g.iloc[mb['start']:mb['end']+1]
        why=low_match(times,mb['start'],mb['end'],ts,float(raw.low.min()),origin,p)
        if why:return None,why
        if not(z['price']>origin and z['price']>a['price']):return None,'not_higher_low'
        return dict(bottom=z['price'],bottom_time=times[z['i']],trigger=h['price'],known=times[z['known']]),'pass'
    zones=st['zones'];after=[z for z in zones if times[z['start']]>=ts or (p['zone_overlap'] and times[z['start']]<=ts<=times[z['end']])]
    if not after:return None,'no_zone_after_origin'
    safe=[z for z in after if z['zd']>t['invalid']]
    if not safe:return None,'zone_below_invalid'
    eligible=[z for z in safe if z['zd']>=origin*(1-p['zone_low_tol'])]
    if not eligible:return None,'zone_below_origin'
    z=eligible[-1];return dict(bottom=z['zd'],bottom_time=times[z['start']],trigger=z['zg'],known=times[z['known']],zone_start=times[z['start']],zone_end=times[z['end']]),'pass'

def update(t,g,p,seed=False):
    from engine_v22 import TERMINAL
    if t['status'] in TERMINAL:return
    bar=g.iloc[-1];ts=str(bar.time);price=float(bar.close);low=float(bar.low);t.setdefault('lifecycle',[])
    def log(state):t['lifecycle'].append(dict(time=ts,state=state,origin=t['origin'],trigger=t.get('trigger')))
    def reset():t.update(trigger=None,major=None,cost=None,level=0,status='forming',evidence=None,level1_time=None,structure_bottom=None)
    if not seed:t['bars']+=1
    if low<=t['invalid']:t.update(status='invalid',invalid_time=ts);log('invalid');return
    if t.get('confirm_time'):return
    if not seed and t['bars']>p['limit']:t['status']='expired';log('expired');return
    if low<t['origin']:t.update(origin=low,buy_date=ts);reset();log('reset')
    if t.get('trigger') is not None and low<t.get('structure_bottom',t['origin']):reset();log('structure_reset')
    if t.get('trigger') is None:
        ev,why=evidence(g,t,p);t['checks'][why]=t['checks'].get(why,0)+1
        if ev:
            t.update(evidence=ev,trigger=ev['trigger'],structure_bottom=ev['bottom'],level=1,status='waiting',level1_time=ts,cost=100*(ev['trigger']/t['origin']-1));log('waiting')
            if t['cost']>p['cost']+1e-9:t['status']='cost_high';log('cost_high');return
    if not seed and t.get('trigger') is not None and ts>t['level1_time'] and price>t['trigger']:
        if price/t['origin']>1+p['cost']/100+1e-9 or 1-t['invalid']/price>.1+1e-9:t['status']='far';log('far');return
        t.update(status='confirmed',level=2,confirm_time=ts,confirm_price=price);log('confirmed')
