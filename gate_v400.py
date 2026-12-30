"""Conservative research admission gate, never a production deployment action."""
from datetime import date
from math import isfinite
from statistics import mean
PERIODS={'train':('2024-01-01','2024-12-31'),'validation':('2025-01-01','2025-12-31'),'holdout':('2026-01-01','2026-12-25')}
POLICY={'cohort':'filtered','side':'B','horizon':5,'cost_percent':0.2,'min_per_period':10,'future_min':30}
INDICES=('000001.SH','000300.SH','399006.SZ','000985.SH')

def nonoverlap(trades):
    result=[];last='';seen=set()
    for t in sorted(trades,key=lambda x:(x['entry'],x['day'])):
        for key in ('day','entry','exit'):date.fromisoformat(t[key])
        if not t['day']<t['entry']<t['exit']:raise ValueError('invalid execution chronology')
        if t['day'] in seen:raise ValueError('duplicate signal date')
        seen.add(t['day'])
        if not isfinite(float(t['gross'])):raise ValueError('invalid gross return')
        if t['entry']>=last:result.append(t);last=t['exit']
    return result

def stats(trades,minimum):
    v=[float(t['gross'])-POLICY['cost_percent'] for t in nonoverlap(trades)]
    m=mean(v) if v else None;trim=mean(sorted(v)[:-1]) if len(v)>1 else None
    return dict(n=len(v),mean=m,without_best=trim,passed=len(v)>=minimum and m>0 and trim>0)

def historical(rows):
    found=[r for r in rows if all(r[k]==POLICY[k] for k in ('cohort','side','horizon'))]
    if len(found)!=1:return dict(status='missing_policy_cohort',periods={})
    r=found[0];trades=r['trades']
    if len(trades)!=r['n']:raise ValueError('inconsistent trade count')
    nonoverlap(trades) # validates even outside period boundaries
    out={}
    for name,(lo,hi) in PERIODS.items():
        subset=[t for t in trades if lo<=t['day']<=hi and t['exit']<=hi];out[name]=stats(subset,POLICY['min_per_period'])
    return dict(status='historical_gate_passed' if all(x['passed'] for x in out.values()) else 'historical_gate_not_passed',periods=out)

def compare_exports(official,shadow,coverage):
    # Explicit coverage means both engines evaluated this stock/day, including no-signal days.
    if official is None or shadow is None or coverage is None:return dict(status='waiting_for_matched_exports',counts={})
    def keys(rows):
        out=set()
        for r in rows:
            code=r['code'];day=r['day'];date.fromisoformat(day)
            if len(code)!=6 or not code.isdigit():raise ValueError('invalid code')
            out.add((code,day))
        return out
    a,b,c=map(keys,(official,shadow,coverage))
    if not c or not a<=c or not b<=c:return dict(status='invalid_or_missing_coverage',counts={})
    return dict(status='comparison_available_not_performance_proof',counts=dict(both=len(a&b),official_only=len(a-b),shadow_only=len(b-a),neither=len(c-(a|b))))

def future_gate(rows,manifest,code):
    if rows is None:return dict(status='waiting_for_future_observations',n=0)
    if manifest['policy']!=POLICY:return dict(status='policy_mismatch',n=0)
    use=[]
    for t in rows:
        if t.get('code')!=code:continue
        if t.get('freeze_id')!=manifest['freeze_id'] or t.get('cohort')!=POLICY['cohort'] or t.get('side')!='B' or t.get('horizon')!=5:raise ValueError('future observation policy mismatch')
        if t['day']<=manifest['frozen_on']:raise ValueError('pre-freeze observation')
        if date.fromisoformat(t['exit'])>date.today():raise ValueError('unmatured future observation')
        # Import is user-attested, not a verified timestamp, so never auto-promote.
        use.append(t)
    r=stats(use,POLICY['future_min']);return dict(status='attested_future_gate_passed' if r['passed'] else 'attested_future_gate_not_passed',**r)
