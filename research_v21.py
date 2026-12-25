import json,os
from pathlib import Path
from collections import Counter
import pandas as pd
import research_v20 as prev
from engine_v20 import structures,setups
from engine_v21 import register,step,TERMINAL
b=prev.b; old=prev.old

def evaluate(d,m,days,calendar):
    syn=b.aggregate(m); stats=Counter(); reasons=Counter(); tracks={}; mismatches={}; skipped=[]; events=[]
    m=m.sort_values('time').reset_index(drop=True); limit=int(os.getenv('TRACK_BARS','40'))
    for day in pd.to_datetime(calendar[-days:]):
        stats['requested']+=1; raw=d[d.date<=day].tail(250).reset_index(drop=True); sd=syn[syn.date<=day].tail(250).reset_index(drop=True)
        valid=len(raw)>=40 and len(sd)>=40 and raw.date.iloc[-1]==day and sd.date.iloc[-1]==day
        if valid:
            rr=raw[raw.date>=sd.date.min()]; cmp=rr.merge(sd,on='date',suffixes=('_raw','_syn'))
            expected={x for x in calendar if str(sd.date.min().date())<=x<=str(day.date())}
            valid=set(sd.date.dt.strftime('%Y-%m-%d'))==expected and len(cmp)==len(sd)==len(rr)
            if valid:
                bad=cmp[(cmp.close_raw-cmp.close_syn).abs()>.01+1e-9]
                for x in bad.itertuples():
                    k=str(x.date.date()); z=mismatches.setdefault(k,dict(date=k,raw=float(x.close_raw),synthetic=float(x.close_syn),diff=round(abs(x.close_raw-x.close_syn),6),relative=round(abs(x.close_raw-x.close_syn)/x.close_raw*100,6),windows=0)); z['windows']+=1
                if len(bad): valid=False; reasons['close_mismatch']+=1; skipped.append(dict(day=str(day.date()),first=str(bad.date.iloc[0].date()),count=len(bad)))
            else: reasons['session_gap']+=1
        else: reasons['missing_or_short']+=1
        # No promotion through an unverified session; stop unconfirmed records on a data gap.
        if not valid:
            for t in tracks.values():
                if t['status'] not in TERMINAL and not t['confirm_time']: t['status']='data_gap'
            continue
        stats['valid']+=1
        mp=m[m.time<day+pd.Timedelta(days=1)]; today=mp[mp.time>=day]
        for t in tracks.values():
            for i,bar in today.iterrows():
                before=t.get('confirm_time'); step(t,bar,m.iloc[max(0,i-319):i+1].reset_index(drop=True),limit)
                if not before and t.get('confirm_time'):
                    events.append(dict(observed=str(day.date()),signal=t['signal'],buy_date=t['buy_date'],confirm_time=t['confirm_time'],cost=t['cost'],markout=old.metrics(d,day)))
        cand,_=setups(sd); rc,_=setups(raw); other={s['signal']:s for s in rc}
        stats['candidate']+=bool(cand); cross=False
        for s in cand:
            r=other.get(s['signal'])
            if not r or abs(r['invalid']-s['invalid'])>.01 or r['start']!=s['start']:
                reasons['structure_conflict']+=1; continue
            cross=True; key=(s['signal'],s['anchor'],s['start'])
            if key not in tracks:
                t=register(s,mp,day)
                if t: tracks[key]=t
                else: reasons['invalid_at_registration']+=1
        stats['cross_verified']+=cross
    for t in tracks.values(): reasons[t['status']]+=1
    return dict(funnel=dict(stats),tracks=list(tracks.values()),events=events,reasons=dict(reasons),mismatches=list(mismatches.values()),skipped=skipped,levels={str(i):sum(t['level']>=i for t in tracks.values()) for i in (1,2,3)},conflicts=[])

def run():
    # Reuse tested fetching/deployment contract from V2.0; preserve its output.
    p=Path('site/research_v20.json'); prior=p.read_bytes() if p.exists() else None
    original=prev.evaluate
    def wrapped(d,m,days,calendar):
        x=evaluate(d,m,days,calendar); base=original(d,m,days,calendar); x['v20_count']=len(base['events']); x['v20_valid']=base['funnel']['valid']; return x
    prev.evaluate=wrapped
    try:
        prev.run(); data=json.loads(p.read_text()); Path('site/research_v21.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    finally:
        prev.evaluate=original
        if prior is None: p.unlink(missing_ok=True)
        else: p.write_bytes(prior)
if __name__=='__main__': run()
