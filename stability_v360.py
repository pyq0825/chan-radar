"""Retrospective chronological holdout, not a previously unseen prospective test."""
from statistics import mean
from math import isfinite
PERIODS={'train':('2024-01-01','2024-12-31'),'validation':('2025-01-01','2025-12-31'),'holdout':('2026-01-01','2026-12-25')}
COSTS=(0.0,0.2,0.5,1.0) # percentage points of entry notional
MIN_N=10

def metrics(trades,cost):
    v=[float(t['gross'])-cost for t in trades]
    if not all(isfinite(x) for x in v):raise ValueError('nonfinite returns')
    pos=sum(x for x in v if x>0);neg=-sum(x for x in v if x<0)
    return dict(n=len(v),mean=mean(v) if v else None,win=100*sum(x>0 for x in v)/len(v) if v else None,pf=pos/neg if neg else None,without_best=mean(sorted(v)[:-1]) if len(v)>1 else None)

def period_trades(trades,period):
    lo,hi=PERIODS[period];out=[];purged=0;seen=set()
    for t in trades:
        day=t['day'];entry=t['entry'];exit=t['exit']
        if not day<entry<exit:raise ValueError('noncausal trade dates')
        key=(day,t['side'])
        if key in seen:raise ValueError('duplicate event')
        seen.add(key)
        if lo<=day<=hi:
            if exit<=hi:out.append(t)
            else:purged+=1
    return out,purged

def nonoverlap(trades):
    result=[];last=''
    for t in sorted(trades,key=lambda x:(x['entry'],x['day'])):
        if t['entry']>=last:result.append(t);last=t['exit']
    return result

def analyze_index(rows):
    summary=[];keys=set()
    for r in rows:
        key=(r['cohort'],r['side'],r['horizon'])
        if key in keys:raise ValueError('duplicate cohort')
        keys.add(key)
        if len(r['trades'])!=r['n'] or any(t['side']!=r['side'] for t in r['trades']):raise ValueError('inconsistent V3.5 input')
        for period in PERIODS:
            trades,purged=period_trades(r['trades'],period)
            for cost in COSTS:
                m=metrics(trades,cost);ind=metrics(nonoverlap(trades),cost)
                summary.append(dict(cohort=key[0],side=key[1],horizon=key[2],period=period,cost=cost,purged=purged,pending_total=r['pending'],nonoverlap_n=ind['n'],nonoverlap_mean=ind['mean'],nonoverlap_without_best=ind['without_best'],**m))
    decisions=[]
    for side in ('B','S'):
        # Selection only on 2024 at fixed 0.2% cost, never holdout ranking.
        candidates=[r for r in summary if r['side']==side and r['period']=='train' and r['cost']==.2 and r['nonoverlap_n']>=MIN_N and r['nonoverlap_mean']>0 and r['nonoverlap_without_best'] is not None and r['nonoverlap_without_best']>0]
        if not candidates:decisions.append(dict(side=side,status='insufficient_training_evidence',selected=None));continue
        pick=sorted(candidates,key=lambda r:(-r['nonoverlap_mean'],r['cohort'],r['horizon']))[0]
        def find(period):return next(r for r in summary if (r['cohort'],r['side'],r['horizon'],r['cost'],r['period'])==(pick['cohort'],side,pick['horizon'],.2,period))
        val=find('validation');hold=find('holdout')
        def passes(x):return x['nonoverlap_n']>=MIN_N and x['nonoverlap_mean']>0 and x['nonoverlap_without_best'] is not None and x['nonoverlap_without_best']>0
        status='validation_not_passed' if not passes(val) else 'holdout_not_passed' if not passes(hold) else 'retrospective_gate_passed'
        decisions.append(dict(side=side,status=status,selected=dict(cohort=pick['cohort'],horizon=pick['horizon']),train=pick,validation=val,holdout=hold))
    return dict(summary=summary,decisions=decisions)
