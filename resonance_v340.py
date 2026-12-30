"""Causal asynchronous resonance on V3.3 confirmed candidates."""
from collections import defaultdict
WINDOWS=(5,10,20)

def analyze_resonance(levels,bars,windows=WINDOWS):
    # bars: ordered real sessions, high/low. No calendar-day approximation.
    dates=[b['day'] for b in bars];index={d:i for i,d in enumerate(dates)}
    if len(index)!=len(dates) or dates!=sorted(dates):raise ValueError('invalid session calendar')
    arrivals=defaultdict(list);contexts=defaultdict(list);missing=0
    for level in levels:
        n=level['level']
        for g in level['trade_groups']:
            day=g['confirmed']
            if day not in index:missing+=1;continue
            prices=[float(x['price']) for x in g['evidence']]
            if not prices:continue
            # Conservative invalidation uses the most restrictive extreme.
            stop=max(prices) if g['side']=='B' else min(prices)
            arrivals[day].append(dict(level=n,side=g['side'],types=g['types'],confirmed=day,stop=stop,stroke_index=g['stroke_index']))
        for z in level['movement_events']:
            if z['event']=='created' and z['confirmed'] in index:contexts[z['confirmed']].append((n,z['trend']))
    results={}
    for window in windows:
        if not isinstance(window,int) or window<1:raise ValueError('invalid window')
        active={};trend={};events=[];audit=[]
        for i,b in enumerate(bars):
            day=b['day']
            for key,g in list(active.items()):
                age=i-index[g['confirmed']]
                broken=b['low']<=g['stop'] if g['side']=='B' else b['high']>=g['stop']
                if age>=window or (age>0 and broken):
                    audit.append(dict(day=day,level=g['level'],side=g['side'],confirmed=g['confirmed'],reason='expired' if age>=window else 'extreme_breached'));del active[key]
            for n,t in contexts[day]:trend[n]=(t,i)
            today=arrivals[day]
            # Batch same-day events: no arbitrary intraday ordering assumptions.
            for n in {g['level'] for g in today}:
                sides={g['side'] for g in today if g['level']==n}
                for key in list(active):
                    if key[0]==n and key[1] not in sides:
                        g=active.pop(key);audit.append(dict(day=day,level=n,side=g['side'],confirmed=g['confirmed'],reason='opposite_signal'))
            batch={}
            for g in today:
                key=(g['level'],g['side'])
                if key not in batch:batch[key]=dict(g,stroke_indices=[g['stroke_index']])
                else:
                    old=batch[key];old['types']=sorted(set(old['types'])|set(g['types']));old['stroke_indices'].append(g['stroke_index']);old['stop']=(max if g['side']=='B' else min)(old['stop'],g['stop'])
            active.update(batch)
            if not today:continue
            for side in sorted({g['side'] for g in today}):
                same=sorted([g for g in active.values() if g['side']==side],key=lambda g:g['level']);opp=sorted([g for g in active.values() if g['side']!=side],key=lambda g:g['level']);base=min(g['level'] for g in today if g['side']==side)
                higher=[(n,t) for n,(t,j) in trend.items() if n>base and i-j<60]
                direction='unknown' if not higher else max(higher)[1]
                aligned=direction==('up_trend_proxy' if side=='B' else 'down_trend_proxy')
                opposed=direction==('down_trend_proxy' if side=='B' else 'up_trend_proxy')
                label='conflict' if opp or opposed else 'resonance' if len(same)>=2 else 'single'
                events.append(dict(day=day,side=side,classification=label,levels=[g['level'] for g in same],opposite_levels=[g['level'] for g in opp],higher_trend=direction,aligned=aligned,age_span=max(i-index[g['confirmed']] for g in same),evidence=same))
        results[str(window)]=dict(events=events,audit=audit,counts={k:sum(e['classification']==k for e in events) for k in ('single','resonance','conflict')})
    return dict(windows=results,missing_calendar_signals=missing,session_count=len(dates))
