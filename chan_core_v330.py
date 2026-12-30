"""Experimental causal Chan-style structural engine, not a canonical implementation."""
from dataclasses import dataclass,asdict

@dataclass(frozen=True)
class Bar:
    time:str
    high:float
    low:float

@dataclass(frozen=True)
class Pivot:
    kind:str
    price:float
    pos:int
    time:str
    confirmed:str

def merged_bars(bars):
    # Only emit a merged bar when its successor is known; tail is provisional.
    out=[];direction=0;current=None
    for b in bars:
        if current is None:current=b;continue
        contained=(b.high<=current.high and b.low>=current.low) or (b.high>=current.high and b.low<=current.low)
        if contained:
            if direction==0: # initial direction unresolved: accumulate envelope, not a pivot
                current=Bar(b.time,max(current.high,b.high),min(current.low,b.low))
            elif direction>0:current=Bar(b.time,max(current.high,b.high),max(current.low,b.low))
            else:current=Bar(b.time,min(current.high,b.high),min(current.low,b.low))
        else:
            direction=1 if b.high>current.high else -1
            out.append((current,b.time));current=b
    return out

def fractals(closed):
    out=[]
    for i in range(1,len(closed)-1):
        a,b,c=[closed[j][0] for j in (i-1,i,i+1)]
        if b.high>max(a.high,c.high) and b.low>max(a.low,c.low):kind,price='top',b.high
        elif b.high<min(a.high,c.high) and b.low<min(a.low,c.low):kind,price='bottom',b.low
        else:continue
        out.append(Pivot(kind,price,i,b.time,closed[i+1][1]))
    return out

def confirmed_pivots(candidates,min_gap=4):
    # Keep pending extreme editable; lock only when a valid opposite appears.
    pending=None;locked=[]
    for p in candidates:
        if pending is None:pending=p;continue
        if p.kind==pending.kind:
            if (p.price>pending.price if p.kind=='top' else p.price<pending.price):pending=p
        elif p.pos-pending.pos>=min_gap and (p.price>pending.price if p.kind=='top' else p.price<pending.price):
            locked.append(Pivot(pending.kind,pending.price,pending.pos,pending.time,p.confirmed));pending=p
    return locked

def higher(pivots):
    # Recursive pivot abstraction; not a formal characteristic-sequence segment.
    candidates=[]
    for i in range(2,len(pivots)-2):
        a,b,c=pivots[i-2],pivots[i],pivots[i+2]
        if b.kind==a.kind==c.kind and (b.price>max(a.price,c.price) if b.kind=='top' else b.price<min(a.price,c.price)):
            candidates.append(Pivot(b.kind,b.price,i,b.time,c.confirmed))
    return confirmed_pivots(candidates,2)

def structures(pivots):
    strokes=[];zones=[];signals=[];active=None;first=None;second_done=False;third_done=False;breakout=False
    for i,(a,b) in enumerate(zip(pivots,pivots[1:])):
        stroke=dict(start=a.time,end=b.time,confirmed=b.confirmed,low=min(a.price,b.price),high=max(a.price,b.price),direction='up' if b.kind=='top' else 'down',amplitude=abs(b.price-a.price),duration=max(1,b.pos-a.pos))
        strokes.append(stroke)
        if i>=2 and active is None:
            trio=strokes[-3:];lo=max(x['low'] for x in trio);hi=min(x['high'] for x in trio)
            if lo<hi:
                active=dict(start=trio[0]['start'],confirmed=b.confirmed,low=lo,high=hi,end=b.time);zones.append(dict(active,event='created'));breakout=False;third_done=False
        elif active is not None:
            if stroke['low']<=active['high'] and stroke['high']>=active['low']:
                active['end']=b.time;zones.append(dict(active,event='extended',confirmed=b.confirmed));breakout=stroke['direction']=='up' and stroke['high']>active['high']
            elif stroke['direction']=='up' and stroke['low']>active['high']:breakout=True
            elif stroke['direction']=='down' and stroke['low']>active['high'] and breakout and not third_done:
                signals.append(dict(kind='B3_proxy',time=b.time,confirmed=b.confirmed,price=b.price));third_done=True
            elif stroke['high']<active['low']:active=None;breakout=False
        if b.kind=='bottom' and i>=2:
            prev=strokes[i-2]
            if b.price<prev['low'] and stroke['amplitude']/stroke['duration']<prev['amplitude']/prev['duration']:
                first=b;second_done=False;signals.append(dict(kind='B1_proxy',time=b.time,confirmed=b.confirmed,price=b.price))
            elif first is not None and not second_done and b.price>first.price:
                signals.append(dict(kind='B2_proxy',time=b.time,confirmed=b.confirmed,price=b.price));second_done=True
            elif first is not None and b.price<=first.price:first=None
    return dict(strokes=strokes,zones=zones,signals=signals)

def feature_sequence(pivots,start,end,direction):
    # Opposite-direction strokes, direction-aware inclusion, preserve endpoint provenance.
    out=[]
    for i in range(start,end):
        a,b=pivots[i:i+2]
        if (b.price>a.price)==(direction=='up'):continue
        x=dict(low=min(a.price,b.price),high=max(a.price,b.price),pivot=i if direction=='up' else i,confirmed=b.confirmed)
        if out and ((x['low']>=out[-1]['low'] and x['high']<=out[-1]['high']) or (x['low']<=out[-1]['low'] and x['high']>=out[-1]['high'])):
            old=out.pop();fn=max if direction=='up' else min;edge='high' if direction=='up' else 'low'
            x=dict(low=fn(old['low'],x['low']),high=fn(old['high'],x['high']),pivot=x['pivot'] if fn(old[edge],x[edge])==x[edge] else old['pivot'],confirmed=x['confirmed'])
        out.append(x)
    return out

def feature_turn(seq,direction):
    if len(seq)<3:return None
    a,b,c=seq[-3:];up=direction=='up';fn=max if up else min
    if not all((b[k]>fn(a[k],c[k]) if up else b[k]<fn(a[k],c[k])) for k in ('high','low')):return None
    gap=a['high']<b['low'] if up else a['low']>b['high']
    return b['pivot'],gap

def segments(pivots):
    result=[];start=0;pending=None
    for end in range(3,len(pivots)):
        direction='up' if pivots[start].kind=='bottom' else 'down'
        first=[(min(pivots[j].price,pivots[j+1].price),max(pivots[j].price,pivots[j+1].price)) for j in range(start,min(start+3,end))]
        if len(first)<3 or max(x[0] for x in first)>=min(x[1] for x in first):continue
        if pending is None:
            turn=feature_turn(feature_sequence(pivots,start,end,direction),direction)
            if turn is None:continue
            k,gap=turn
            if k-start<3 or (pivots[k].price<=pivots[start].price if direction=='up' else pivots[k].price>=pivots[start].price):continue
            if gap:pending=k;continue
        else:
            k=pending;reverse='down' if direction=='up' else 'up'
            # Conservative gap branch: reverse sequence must form its own turning fractal.
            if any((p.price>pivots[k].price if direction=='up' else p.price<pivots[k].price) for p in pivots[k+1:end+1]):pending=None;continue
            if feature_turn(feature_sequence(pivots,k,end,reverse),reverse) is None:continue
            gap=True
        a,b=pivots[start],pivots[k]
        result.append(dict(start=a.time,end=b.time,confirmed=pivots[end].confirmed,start_price=a.price,end_price=b.price,direction=direction,stroke_count=k-start,rule='gap_reverse' if gap else 'no_gap',start_pos=start,end_pos=k))
        start=k;pending=None
    return result

def momentum_series(closes):
    # Causal EMA, warm-up 60 observations; values are not future-adjusted.
    result={};fast=slow=dea=None
    for i,(day,c) in enumerate(closes):
        fast=c if fast is None else fast+(c-fast)*2/13
        slow=c if slow is None else slow+(c-slow)*2/27
        dif=fast-slow;dea=dif if dea is None else dea+(dif-dea)*2/10
        if i>=59:result[day]=2*(dif-dea)
    return result

def movement_strength(stroke,hist):
    vals=[v for day,v in hist.items() if stroke['start']<day<=stroke['end']]
    sign=1 if stroke['direction']=='up' else -1
    area=sum(max(0,sign*v) for v in vals) if vals and min(hist)<=stroke['start'] and stroke['end'] in hist else None
    return dict(speed=stroke['amplitude']/stroke['duration'],macd_area=area,observations=len(vals))

def classify_zones(previous,current):
    if previous is None:return 'single_zone'
    if current['low']>previous['high']:return 'up_trend_proxy'
    if current['high']<previous['low']:return 'down_trend_proxy'
    return 'overlapping_zones'

def movement_analysis(strokes,hist=None):
    hist=hist or {};events=[];div=[];active=None;previous=None;seed=0;departure=None
    for i,x in enumerate(strokes):
        if active is None:
            if i-seed<2:continue
            trio=strokes[i-2:i+1];lo=max(t['low'] for t in trio);hi=min(t['high'] for t in trio)
            if lo>=hi:continue
            active=dict(zone_id=len([e for e in events if e['event']=='created'])+1,low=lo,high=hi,start=trio[0]['start'],end=x['end'],confirmed=x['confirmed'],start_index=i-2)
            active['trend']=classify_zones(previous,active);events.append(dict(active,event='created'));departure=None;continue
        if departure is not None:
            j,side=departure;d=strokes[j]
            outside=x['low']>active['high'] if side=='up' else x['high']<active['low']
            if outside and x['direction']!=side:
                events.append(dict(active,event='closed_'+side,end=x['end'],confirmed=x['confirmed'],stroke_index=i,retest_price=x['low'] if side=='up' else x['high']))
                refs=[t for t in strokes[max(0,active['start_index']-3):active['start_index']] if t['direction']==side]
                if refs:
                    a=refs[-1];sa=movement_strength(a,hist);sb=movement_strength(d,hist)
                    new_extreme=d['high']>a['high'] if side=='up' else d['low']<a['low']
                    weak=sa['macd_area'] is not None and sb['macd_area'] is not None and sa['macd_area']>0 and sb['macd_area']<sa['macd_area'] and sb['speed']<sa['speed']
                    if new_extreme and weak:
                        trend=active['trend']==side+'_trend_proxy'
                        kind='trend_divergence_proxy' if trend else 'range_divergence_proxy' if active['trend']=='single_zone' else 'unclassified_divergence_proxy'
                        div.append(dict(kind=kind,direction=side,confirmed=x['confirmed'],time=d['end'],price=d['high'] if side=='up' else d['low'],stroke_index=i,zone_id=active['zone_id'],reference_end=a['end'],reference_area=sa['macd_area'],departure_area=sb['macd_area'],reference_speed=sa['speed'],departure_speed=sb['speed']))
                previous=active;active=None;departure=None;seed=i+1;continue
            departure=None
        # Crossing stroke's endpoint must move outside; next opposite stroke confirms exit.
        endpoint=x['high'] if x['direction']=='up' else x['low']
        if x['direction']=='up' and endpoint>active['high']:departure=(i,'up')
        elif x['direction']=='down' and endpoint<active['low']:departure=(i,'down')
        if x['low']<=active['high'] and x['high']>=active['low']:
            events.append(dict(active,event='extended',end=x['end'],confirmed=x['confirmed']))
    return dict(movement_events=events,divergences=div)

def trade_points(strokes,movement):
    # Event-driven research candidates; never backdate availability to the extreme.
    firsts={};thirds={}
    for d in movement['divergences']:
        if d['kind']=='trend_divergence_proxy':firsts.setdefault(d['stroke_index'],[]).append(d)
    for z in movement['movement_events']:
        if z['event'] in ('closed_up','closed_down'):thirds.setdefault(z['stroke_index'],[]).append(z)
    pending=None;out=[];audit=[]
    for i,x in enumerate(strokes):
        if pending is not None:
            side=pending['side'];correct=x['direction']==('down' if side=='B' else 'up')
            if correct:
                price=x['low'] if side=='B' else x['high'];valid=price>pending['price'] if side=='B' else price<pending['price']
                if valid:out.append(dict(kind=side+'2_candidate',time=x['end'],confirmed=x['confirmed'],price=price,stroke_index=i,zone_id=pending['zone_id'],basis='first_pullback_after_confirmed_1',parent_confirmed=pending['confirmed']))
                else:audit.append(dict(event='second_invalidated',side=side,confirmed=x['confirmed'],stroke_index=i))
                pending=None
        for d in firsts.get(i,[]):
            side='B' if d['direction']=='down' else 'S'
            out.append(dict(kind=side+'1_candidate',time=d['time'],confirmed=d['confirmed'],price=d['price'],stroke_index=i,zone_id=d['zone_id'],basis=d['kind']))
            pending=dict(side=side,price=d['price'],zone_id=d['zone_id'],confirmed=d['confirmed'])
        for z in thirds.get(i,[]):
            side='B' if z['event']=='closed_up' else 'S'
            out.append(dict(kind=side+'3_candidate',time=z['end'],confirmed=z['confirmed'],price=z['retest_price'],stroke_index=i,zone_id=z['zone_id'],basis='confirmed_zone_exit_retest'))
    # Keep different types as evidence; group one event per confirmation stroke and side.
    grouped={}
    for x in out:
        key=(x['stroke_index'],x['kind'][0]);g=grouped.setdefault(key,dict(stroke_index=key[0],side=key[1],confirmed=x['confirmed'],types=[],evidence=[]))
        if x['kind'] not in g['types']:g['types'].append(x['kind']);g['evidence'].append(x)
    return dict(trade_points=out,trade_groups=list(grouped.values()),trade_audit=audit)

def analyze(bars,levels=3,closes=None):
    closed=merged_bars(bars);fx=fractals(closed);p=confirmed_pivots(fx);out=[]
    hist=momentum_series(closes or [])
    for level in range(levels):
        seg=segments(p);base=structures(p);movement=movement_analysis(base['strokes'],hist);out.append(dict(level=level,pivots=[asdict(x) for x in p],segments=seg,**base,**movement,**trade_points(base['strokes'],movement)))
        # Only confirmed segment endpoints feed next level; first endpoint inherits first confirmation.
        nxt=[]
        if seg:
            a=p[seg[0]['start_pos']];nxt.append(Pivot(a.kind,a.price,0,a.time,seg[0]['confirmed']))
            for j,x in enumerate(seg,1):
                b=p[x['end_pos']];nxt.append(Pivot(b.kind,b.price,j,b.time,x['confirmed']))
        p=nxt
    groups={}
    for item in out:
        for sig in item['signals']:groups.setdefault(sig['confirmed'],set()).add(item['level'])
    return dict(closed_bars=len(closed),fractals=[asdict(x) for x in fx],levels=out,resonance=[dict(confirmed=k,levels=sorted(v)) for k,v in sorted(groups.items()) if len(v)>1])
