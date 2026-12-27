from statistics import mean,median
HORIZONS=(1,3,5,10,20)
STRATEGIES=('5d','10d','20d','invalid','S1','S2','S3','any','joint','combined')

def simulate(bars,calendar,track,sells=(),joint=(),fee=.001,slip=.001):
    by={str(b[0])[:10]:b for b in bars}; cal=[str(x)[:10] for x in calendar]; signal=str(track['confirm_time'])[:10]
    out=dict(horizons={},exits={k:None for k in STRATEGIES},entry=None)
    if signal not in cal:return out
    future=cal[cal.index(signal)+1:]; seq=[]
    for t in future[:21]:
        if t not in by:break
        seq.append((t,by[t]))
    if not seq:return out
    entry=seq[0][1][1]*(1+slip);out['entry']=seq[0][0];out['entry_price']=entry
    net=lambda p:100*(p*(1-slip)*(1-fee)/(entry*(1+fee))-1)
    flags={}
    for e in sells:
        if e['status']=='confirmed':flags.setdefault(str(e['resolution'])[:10],set()).add(e['kind'])
    for e in joint:flags.setdefault(str(e['available'])[:10],set()).add('joint')
    for n in HORIZONS:
        if len(seq)<=n:continue
        observed=[b for _,b in seq[:n]];out['horizons'][str(n)]=dict(net=net(seq[n][1][1]),mfe=100*(max(b[2] for b in observed)/entry-1),mae=100*(min(b[3] for b in observed)/entry-1),invalid=any(b[3]<=track['invalid'] for b in observed))
    for j,(t,b) in enumerate(seq[:20]):
        if j+1>=len(seq):break
        f=set(flags.get(t,()));bad=b[3]<=track['invalid'];sell=bool(f&{'S1','S2','S3'})
        for k in STRATEGIES:
            if out['exits'][k] is not None:continue
            hit=k==str(j+1)+'d' or k in f or (k=='invalid' and bad) or (k=='any' and sell) or (k=='combined' and (sell or bad))
            if hit or j==19:out['exits'][k]=dict(exit=seq[j+1][0],net=net(seq[j+1][1][1]),reason=k if hit else 'time_cap',days=j+1)
    return out

def stats(values):
    return dict(n=len(values),mean=mean(values) if values else None,median=median(values) if values else None,positive=100*sum(v>0 for v in values)/len(values) if values else None)
