import json,os
from pathlib import Path
from collections import Counter
import pandas as pd
import research_v20 as prev
from engine_v20 import setups,structures
from engine_v21 import register
from engine_v22 import PROFILES,TERMINAL,quality,update
b=prev.b; old=prev.old

def evaluate(d,m,days,calendar):
    m=m.sort_values('time').reset_index(drop=True); syn=b.aggregate(m); contexts=[]
    for day in pd.to_datetime(calendar[-days:]):
        raw=d[d.date<=day].tail(250).reset_index(drop=True); sd=syn[syn.date<=day].tail(250).reset_index(drop=True)
        ok=len(raw)>=40 and len(sd)>=40 and raw.date.iloc[-1]==day and sd.date.iloc[-1]==day
        if not ok: contexts.append((day,None,None,None)); continue
        rr=raw[raw.date>=sd.date.min()]; cmp=rr.merge(sd,on='date',suffixes=('_raw','_syn'))
        expected={x for x in calendar if str(sd.date.min().date())<=x<=str(day.date())}
        if set(sd.date.dt.strftime('%Y-%m-%d'))!=expected or len(cmp)!=len(sd) or len(rr)!=len(sd): contexts.append((day,None,None,None)); continue
        cand,_=setups(sd); rc,_=setups(raw); other={s['signal']:s for s in rc}
        contexts.append((day,cmp,cand,other))
    variants={}
    for name,p in PROFILES.items():
        tracks={}; events=[]; stats=Counter(); rejects=Counter()
        for day,cmp,cand,other in contexts:
            if cmp is None or not quality(cmp,p):
                rejects['quality_or_gap']+=1
                for t in tracks.values():
                    if t['status'] not in TERMINAL: t['status']='data_gap'
                continue
            stats['valid']+=1; stats['candidate_days']+=bool(cand); mp=m[m.time<day+pd.Timedelta(days=1)]; today=mp[mp.time>=day]
            for t in tracks.values():
                if t['status'] in TERMINAL: continue
                if not quality(cmp,p,t['anchor']): t['status']='data_conflict'; continue
                # Check current critical raw and synthetic lows against original boundary.
                if float(cmp.loc[cmp.date>=pd.Timestamp(t['start']),'low_raw'].min())<=t['invalid'] and float(today.low.min())>t['invalid']:
                    t['status']='data_conflict'; continue
                for i,bar in today.iterrows():
                    before=t.get('confirm_time'); update(t,m.iloc[max(0,i-319):i+1].reset_index(drop=True),p)
                    if not before and t.get('confirm_time'):
                        events.append(dict(observed=str(day.date()),signal=t['signal'],confirm_time=t['confirm_time'],cost=t['cost'],bars=t['bars'],markout=old.metrics(d,day)))
            for s in cand:
                r=other.get(s['signal'])
                if not r or abs(r['invalid']-s['invalid'])>.01 or r['start']!=s['start'] or not quality(cmp,p,s['anchor']): rejects['structure_conflict']+=1; continue
                key=(s['signal'],s['anchor'],s['start'])
                if key not in tracks:
                    t=register(s,mp,day)
                    if t:
                        t['checks']={}; tracks[key]=t
                        if p['seed']: update(t,mp.tail(320).reset_index(drop=True),p,seed=True)
        checks=Counter(); states=Counter()
        for t in tracks.values(): checks.update(t['checks']); states[t['status']]+=1
        variants[name]=dict(valid=stats['valid'],candidate_days=stats['candidate_days'],tracks=list(tracks.values()),events=events,checks=dict(checks),states=dict(states),rejects=dict(rejects),levels={str(i):sum(t['level']>=i for t in tracks.values()) for i in (1,2,3)},params=p)
    g=m.tail(320).reset_index(drop=True); st=structures(g)
    chart=dict(bars=b.bars(g,'time'),pivots=[dict(date=str(g.time.iloc[x['i']]),price=x['price']) for x in st['stable']],zones=[dict(start=str(g.time.iloc[z['start']]),end=str(g.time.iloc[z['end']]),zd=z['zd'],zg=z['zg']) for z in st['zones']])
    return dict(variants=variants,minute_chart=chart,funnel={"valid":variants["baseline"]["valid"]})

def run():
    p=Path('site/research_v20.json'); prior=p.read_bytes() if p.exists() else None; original=prev.evaluate
    prev.evaluate=evaluate
    try:
        prev.run(); data=json.loads(p.read_text()); Path('site/research_v22.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    finally:
        prev.evaluate=original
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
