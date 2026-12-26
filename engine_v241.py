import pandas as pd
from engine_v20 import structures
from engine_v24 import STRATEGIES,simulate as baseline,sell_evidence
DYNAMIC=('structure','trail3','trail5','trail8','profit','atr2','atr3','dynamic_combined')
ALL=STRATEGIES+DYNAMIC

def simulate(d,t,calendar):
    out=baseline(d,t,calendar); out.update({k:dict(status='pending') for k in DYNAMIC})
    d=d.sort_values('date').reset_index(drop=True); dates=list(d.date.dt.strftime('%Y-%m-%d')); signal=t['confirm_time'][:10]; cal=list(calendar)
    if signal not in cal:return out
    future=cal[cal.index(signal)+1:]
    if not future or future[0] not in dates:return out
    i=dates.index(future[0]); entry=float(d.open.iloc[i])*1.001; peak=entry; cp=entry; dd=0; floor=float(t['invalid']); pending={}
    tr=pd.concat([d.high-d.low,(d.high-d.close.shift()).abs(),(d.low-d.close.shift()).abs()],axis=1).max(axis=1); atr=tr.rolling(14).mean()
    for j in range(i,min(i+21,len(d),i+len(future))):
        if dates[j]!=future[j-i]:break
        for k,(reason,at,draw) in list(pending.items()):
            ex=float(d.open.iloc[j])*.999;out[k]=dict(status='closed',reason=reason,signal_date=at,entry_date=dates[i],exit_date=dates[j],days=j-i,net=100*(ex*.999/(entry*1.001)-1),drawdown=draw);del pending[k]
        g=d.iloc[:j+1].tail(250).reset_index(drop=True); close=float(g.close.iloc[-1]);peak=max(peak,float(g.high.iloc[-1]));cp=max(cp,close);dd=min(dd,100*(close/cp-1))
        for p in structures(g)['stable']:
            if p['t']=='L' and str(g.date.iloc[p['i']].date())>=dates[i]:floor=max(floor,p['price'])
        flags=set();
        if close<=floor:flags.add('structure')
        for n in (3,5,8):
            if close<=peak*(1-n/100):flags.add('trail'+str(n))
        if peak>=entry*1.05 and close<=entry*1.02:flags.add('profit')
        for n in (2,3):
            if pd.notna(atr.iloc[j]) and close<=peak-n*atr.iloc[j]:flags.add('atr'+str(n))
        if flags.intersection({'structure','profit','trail5'}) or sell_evidence(g):flags.add('dynamic_combined')
        for k in DYNAMIC:
            if out[k]['status']=='closed':continue
            if k in flags or j-i+1==20:pending[k]=(k if k in flags else 'time_cap',dates[j],dd)
    return out
