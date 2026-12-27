import math
from collections import Counter

def diagnose(rows,fields):
    issues=[];keys=[(r[0],r[1] if 'time' in fields else '') for r in rows];counts=Counter(keys)
    for row,key in zip(rows,keys):
        d=dict(zip(fields,row));bad=[];n={}
        for f in ('open','high','low','close','volume'):
            try:
                x=float(d[f]);n[f]=x
                if not math.isfinite(x) or x<0 or (f!='volume' and x==0):bad.append(f)
            except (ValueError,TypeError,KeyError):bad.append(f)
        if len(n)==5:
            if n['high']<max(n['open'],n['close'],n['low']):bad.append('high<OHLC')
            if n['low']>min(n['open'],n['close'],n['high']):bad.append('low>OHLC')
        if counts[key]>1:bad.append('duplicate timestamp')
        if not key[0] or ('time' in fields and not key[1]):bad.append('missing timestamp')
        if bad:issues.append(dict(row=d,fields=bad))
        if len(issues)>=5:break
    return issues
