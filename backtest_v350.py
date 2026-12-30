"""Fixed-horizon index event study; not a portfolio or short-sale simulation."""
from statistics import mean
HORIZONS=(5,10,20)
COST=0.002

def evaluate(bars,events,horizon,cost=COST):
    days=[b['day'] for b in bars];lookup={d:i for i,d in enumerate(days)}
    if len(lookup)!=len(days) or days!=sorted(days):raise ValueError('invalid calendar')
    trades=[];pending=0;seen=set()
    for e in sorted(events,key=lambda x:(x['day'],x['side'])):
        key=(e['day'],e['side'])
        if key in seen:continue
        seen.add(key)
        if e['day'] not in lookup:raise ValueError('signal outside calendar')
        start=lookup[e['day']]+1;end=start+horizon
        if end>=len(bars):pending+=1;continue
        p=bars[start]['open'];q=bars[end]['open'];sign=1 if e['side']=='B' else -1
        gross=sign*(q/p-1);net=gross-cost
        # Close-marked directional path; next opening exit included. Not intraday drawdown.
        path=[0]+[sign*(b['close']/p-1)-cost for b in bars[start:end]]+[net];peak=0;dd=0
        for v in path:peak=max(peak,v);dd=min(dd,v-peak)
        trades.append(dict(day=e['day'],side=e['side'],entry=days[start],exit=days[end],entry_price=p,exit_price=q,gross=100*gross,net=100*net,drawdown=100*dd))
    vals=[t['net'] for t in trades];wins=[v for v in vals if v>0];loss=[v for v in vals if v<0];n=len(vals)
    return dict(n=n,pending=pending,mean=mean(vals) if n else None,win=100*len(wins)/n if n else None,pf=sum(wins)/-sum(loss) if loss else None,mean_dd=mean(t['drawdown'] for t in trades) if n else None,worst_dd=min(t['drawdown'] for t in trades) if n else None,trades=trades)

def study(bars,analysis,resonance):
    cohorts={};base=next((l for l in analysis['levels'] if l['level']==0),None)
    if base:
        for s in base['signals']:cohorts.setdefault('legacy_'+s['kind'],[]).append(dict(day=s['confirmed'],side=s['kind'][0]))
        for g in base['trade_groups']:
            for kind in g['types']:cohorts.setdefault('new_'+kind,[]).append(dict(day=g['confirmed'],side=g['side']))
        cohorts['legacy_all']=[dict(day=s['confirmed'],side=s['kind'][0]) for s in base['signals']]
        cohorts['new_all']=[dict(day=g['confirmed'],side=g['side']) for g in base['trade_groups']]
    for w,r in resonance['windows'].items():
        e=r['events'];cohorts[w+'_all']=e;cohorts[w+'_filtered']=[x for x in e if x['classification']!='conflict']
        for k in ('single','resonance','conflict'):cohorts[w+'_'+k]=[x for x in e if x['classification']==k]
    out=[]
    for name,events in sorted(cohorts.items()):
        for side in ('B','S'):
            for h in HORIZONS:out.append(dict(cohort=name,side=side,horizon=h,**evaluate(bars,[e for e in events if e['side']==side],h)))
    return out
