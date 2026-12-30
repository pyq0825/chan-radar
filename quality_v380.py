"""Research-only evidence grading; no fitted weights or production changes."""
from collections import defaultdict

def lifecycle(events):
    state={}
    for x in events:
        key=(x['start'],x['end'],x['issued']);state[key]=x['event']
    counts={k:sum(v==k for v in state.values()) for k in ('candidate','confirmed','invalidated','superseded')}
    resolved=sum(counts[k] for k in ('confirmed','invalidated','superseded'))
    return dict(total=len(state),pending=counts['candidate'],resolved=resolved,confirmed=counts['confirmed'],invalidated=counts['invalidated'],superseded=counts['superseded'],confirmation_rate=100*counts['confirmed']/resolved if resolved else None)

def grade(paths,calendar):
    ix={d:i for i,d in enumerate(calendar)};by=defaultdict(list)
    if len(ix)!=len(calendar) or calendar!=sorted(calendar):raise ValueError('invalid calendar')
    for path,levels in paths.items():
        for l in levels:
            for g in l['trade_groups']:
                if g['confirmed'] not in ix:raise ValueError('unknown confirmation day')
                by[g['confirmed']].append(dict(path=path,level=l['level'],side=g['side'],types=g['types'],day=g['confirmed'],extreme=min(x['time'] for x in g['evidence'])))
    out=[]
    # Compare contemporaneous confirmations only. Earlier signals are not assumed active.
    for day,items in sorted(by.items()):
        for side in sorted({x['side'] for x in items}):
            same=[x for x in items if x['side']==side];opp=[x for x in items if x['side']!=side];p=sorted({x['path'] for x in same});higher=sorted({(x['path'],x['level']) for x in same if x['level']>0});delay=max(ix[day]-ix[x['extreme']] for x in same)
            if delay<0:raise ValueError('future extreme')
            label='conflict' if opp else 'A' if len(p)>=2 and len({x['level'] for x in same})>=2 else 'B' if len(p)>=2 else 'C'
            out.append(dict(day=day,side=side,grade=label,paths=p,higher_levels=[list(x) for x in higher],delay=delay,delay_band='0_10' if delay<=10 else '11_30' if delay<=30 else '31_plus',evidence=same))
    return out
