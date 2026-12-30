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

def analyze(bars,levels=3):
    closed=merged_bars(bars);fx=fractals(closed);p=confirmed_pivots(fx);out=[]
    for level in range(levels):
        out.append(dict(level=level,pivots=[asdict(x) for x in p],**structures(p)));p=higher(p)
    groups={}
    for item in out:
        for sig in item['signals']:groups.setdefault(sig['confirmed'],set()).add(item['level'])
    resonance=[dict(confirmed=k,levels=sorted(v)) for k,v in sorted(groups.items()) if len(v)>1]
    return dict(closed_bars=len(closed),fractals=[asdict(x) for x in fx],levels=out,resonance=resonance)
