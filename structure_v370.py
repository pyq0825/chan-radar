"""Parallel structural diagnostics; no replacement of V3.3 signals."""
from statistics import mean

def latency(items,calendar,end_key='time'):
    ix={d:i for i,d in enumerate(calendar)};v=[ix[x['confirmed']]-ix[x[end_key]] for x in items if x['confirmed'] in ix and x[end_key] in ix]
    if any(n<0 for n in v):raise ValueError('negative confirmation delay')
    return dict(n=len(v),mean=mean(v) if v else None,max=max(v) if v else None)

def reversal_segments(pivots):
    # Alternative heuristic: three overlapping initial strokes, endpoint extreme,
    # then a reversal through the preceding opposite pivot. Only locked pivots used.
    out=[];start=0
    for end in range(3,len(pivots)):
        if end-start<3:continue
        direction='up' if pivots[start]['kind']=='bottom' else 'down'
        up=direction=='up';kind='top' if up else 'bottom'
        first=[sorted((pivots[j]['price'],pivots[j+1]['price'])) for j in range(start,start+3)]
        if max(x[0] for x in first)>=min(x[1] for x in first):
            start+=1;continue
        candidates=[j for j in range(start+3,end) if pivots[j]['kind']==kind]
        if not candidates:continue
        k=(max if up else min)(candidates,key=lambda j:pivots[j]['price'])
        # Require the endpoint to be the extreme of the entire leg, not just late candidates.
        if any((pivots[j]['price']>pivots[k]['price'] if up else pivots[j]['price']<pivots[k]['price']) for j in range(start,end+1)):continue
        q=pivots[end];threshold=pivots[k-1]['price']
        if q['kind']==kind or not (q['price']<threshold if up else q['price']>threshold):continue
        a,b=pivots[start],pivots[k]
        out.append(dict(start=a['time'],end=b['time'],confirmed=q['confirmed'],direction=direction,start_price=a['price'],end_price=b['price'],stroke_count=k-start,rule='reversal_break_proxy'));start=k
    return out

def candidate_events(pivots,strict,feature_callback):
    # Run each historical prefix; candidate is observable, not a confirmed segment.
    events=[];pending=None;seen=set();start=0;confirmed_count=0
    for end in range(3,len(pivots)):
        day=pivots[end]['confirmed']
        while confirmed_count<len(strict) and strict[confirmed_count]['confirmed']<=day:
            s=strict[confirmed_count]
            if pending is not None:
                events.append(dict(pending,event='confirmed' if pending['end']==s['end'] else 'superseded',observed=day));pending=None
            start=s['end_pos'];confirmed_count+=1
        if end-start<3:continue
        if pending is not None:
            q=pivots[end];up=pending['direction']=='up'
            if q['price']>pending['price'] if up else q['price']<pending['price']:
                events.append(dict(pending,event='invalidated',observed=day));pending=None
        if pending is not None:continue
        direction='up' if pivots[start]['kind']=='bottom' else 'down'
        turn=feature_callback(start,end,direction)
        if turn is None:continue
        k,gap=turn
        if k-start<3 or k>=end or (start,k) in seen:continue
        seen.add((start,k));pending=dict(start=pivots[start]['time'],end=pivots[k]['time'],price=pivots[k]['price'],direction=direction,gap=gap,issued=day)
        events.append(dict(pending,event='candidate',observed=day))
    return events

def compare(strict,alternative,calendar):
    ix={d:i for i,d in enumerate(calendar)};lookup={(x['start'],x['end'],x['direction']):x for x in strict};matches=[]
    for x in alternative:
        y=lookup.get((x['start'],x['end'],x['direction']))
        if y and x['confirmed'] in ix and y['confirmed'] in ix:matches.append(dict(start=x['start'],end=x['end'],strict_confirmed=y['confirmed'],alternative_confirmed=x['confirmed'],days_saved=ix[y['confirmed']]-ix[x['confirmed']]))
    return dict(strict_n=len(strict),alternative_n=len(alternative),matched_n=len(matches),matches=matches,strict_delay=latency(strict,calendar,'end'),alternative_delay=latency(alternative,calendar,'end'))


def recursive_alternative(pivots,depth=3):
    result=[];p=pivots
    for level in range(depth):
        seg=reversal_segments(p);result.append(dict(level=level,pivot_n=len(p),segment_n=len(seg),segments=seg))
        if not seg:p=[];continue
        # Do not bridge discontinuities between confirmed alternative segments.
        chain=[seg[0]]
        for x in seg[1:]:
            if x['start']!=chain[-1]['end']:break
            chain.append(x)
        a=chain[0];p=[dict(kind='bottom' if a['direction']=='up' else 'top',price=a['start_price'],time=a['start'],confirmed=a['confirmed'])]
        for x in chain:p.append(dict(kind='top' if x['direction']=='up' else 'bottom',price=x['end_price'],time=x['end'],confirmed=x['confirmed']))
    return result
