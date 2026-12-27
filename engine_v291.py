from collections import Counter
from statistics import mean,median
from engine_v29 import STRATEGIES,simulate
RISK=('stop3','stop5','stop8','profit5','profit10','profit15','atr','trail3','trail5','structure_trail')
ALL=STRATEGIES+RISK

def diagnose(tracks):
    status=Counter();checks=Counter();affected=Counter();confirmed=waiting=0
    for t in tracks:
        status[t.get('status','unknown')]+=1;confirmed+=bool(t.get('confirm_time'));waiting+=bool(t.get('confirm_time') or t.get('level1_time') or any(e.get('state')=='waiting' for e in t.get('lifecycle',[])))
        for k,v in t.get('checks',{}).items():
            checks[k]+=v;affected[k]+=int(v>0)
    return dict(candidates=len(tracks),confirmed=confirmed,waiting=waiting,status=dict(status),checks=dict(checks),affected=dict(affected))

def experiment(bars,calendar,track,sells=(),joint=(),fee=.001,slip=.001):
    old=simulate(bars,calendar,track,sells,joint,fee,slip);out=dict.fromkeys(ALL);out.update(old['exits']);entry_day=old['entry'];
    if entry_day is None:return out
    by={str(b[0])[:10]:b for b in bars};cal=[str(x)[:10] for x in calendar];i=cal.index(entry_day);seq=[]
    for t in cal[i:i+21]:
        if t not in by:break
        seq.append((t,by[t]))
    entry=old['entry_price'];hist=[b for b in bars if str(b[0])[:10]<entry_day];tr=[max(b[2]-b[3],abs(b[2]-a[4]),abs(b[3]-a[4])) for a,b in zip(hist,hist[1:])];atr=mean(tr[-14:]) if len(tr)>=14 else None
    peak=entry
    for j,(t,b) in enumerate(seq[:20]):
        if j+1>=len(seq):break
        c=b[4];peak=max(peak,c);flags={k:c<=entry*(1-n/100) for k,n in [('stop3',3),('stop5',5),('stop8',8)]};flags.update({k:c>=entry*(1+n/100) for k,n in [('profit5',5),('profit10',10),('profit15',15)]});flags.update(atr=atr is not None and c<=entry-2*atr,trail3=c<=peak*.97,trail5=c<=peak*.95,structure_trail=b[3]<=track['invalid'] or c<=peak*.95)
        for k in RISK:
            if k=='atr' and atr is None:continue
            if out[k] is None and (flags[k] or j==19):
                price=seq[j+1][1][1]*(1-slip);out[k]=dict(exit=seq[j+1][0],net=100*(price*(1-fee)/(entry*(1+fee))-1),reason=k if flags[k] else 'time_cap',days=j+1)
    for k,v in out.items():
        if not v:continue
        n=v['days'];observed=[b for _,b in seq[:n]];peak=entry;mdd=0
        for b in observed:
            peak=max(peak,b[4]);mdd=min(mdd,100*(b[4]/peak-1))
        exit_open=seq[n][1][1];mdd=min(mdd,100*(exit_open/peak-1));mfe=100*(max([entry,exit_open]+[b[2] for b in observed])/entry-1);mae=100*(min([entry,exit_open]+[b[3] for b in observed])/entry-1)
        v.update(mdd=mdd,mfe=mfe,mae=mae,giveback=mfe-v['net'])
        idx=i+n;after=cal[idx+1:idx+6];v['after5']=100*(by[after[-1]][4]/exit_open-1) if len(after)==5 and all(t in by for t in after) else None
    return out

def summarize(rows):
    common=[e for e in rows if all(e['exits'].get(k) is not None for k in ALL)];out=[]
    for k in ALL:
        closed=[e['exits'][k] for e in rows if e['exits'].get(k) is not None];v=[e['exits'][k] for e in common];nets=[x['net'] for x in v];pos=[x for x in nets if x>0];neg=[x for x in nets if x<0];avg=lambda key:mean([x[key] for x in v if x.get(key) is not None]) if any(x.get(key) is not None for x in v) else None
        out.append(dict(strategy=k,total=len(rows),closed=len(closed),common=len(v),trigger=sum(x['reason']!='time_cap' for x in closed),cap=sum(x['reason']=='time_cap' for x in closed),mean=mean(nets) if nets else None,median=median(nets) if nets else None,days=avg('days'),mdd=avg('mdd'),giveback=avg('giveback'),after5=avg('after5'),pf=sum(pos)/-sum(neg) if neg else None,payoff=mean(pos)/-mean(neg) if pos and neg else None))
    return out
