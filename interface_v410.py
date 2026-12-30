"""Offline, read-only research interface. All times are China local bar-end times."""
import csv,math
from datetime import datetime,date,time,timedelta
from collections import defaultdict
from chan_core_v330 import Bar,analyze
from gate_v400 import compare_exports
FRAMES=(15,30,60)
SLOTS=tuple((datetime.combine(date(2000,1,1),time(h,m))+timedelta(minutes=i)).strftime('%H:%M') for h,m in ((9,30),(13,0)) for i in range(15,121,15))

def read_bars(path,asof):
    rows=[];seen=set()
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            t=datetime.strptime(r['time'],'%Y-%m-%d %H:%M');key=t.strftime('%Y-%m-%d %H:%M')
            if key in seen:raise ValueError('duplicate bar: '+key)
            seen.add(key)
            if t.weekday()>4 or key[11:] not in SLOTS:raise ValueError('invalid session end: '+key)
            v={k:float(r[k]) for k in ('open','high','low','close')}
            if not all(math.isfinite(x) and x>0 for x in v.values()) or v['high']<max(v.values()) or v['low']>min(v.values()):raise ValueError('invalid OHLC: '+key)
            if t<=asof:rows.append(dict(time=key,**v))
    return sorted(rows,key=lambda r:r['time'])

def aggregate(rows,minutes):
    if minutes not in FRAMES:raise ValueError('unsupported timeframe')
    days=defaultdict(dict)
    for r in rows:days[r['time'][:10]][r['time'][11:]]=r
    out=[];missing=0
    for day,slots in sorted(days.items()):
        # Exclude the whole incomplete day, including partial current session.
        if set(slots)!=set(SLOTS):missing+=1;continue
        n=minutes//15
        for i in range(0,16,n):
            a=[slots[t] for t in SLOTS[i:i+n]]
            out.append(dict(time=a[-1]['time'],open=a[0]['open'],close=a[-1]['close'],high=max(x['high'] for x in a),low=min(x['low'] for x in a)))
    return out,missing

def signals(rows,frame):
    # For daily completeness rule, availability is at least that day's close.
    result=analyze([Bar(r['time'],r['high'],r['low']) for r in rows],closes=[(r['time'],r['close']) for r in rows]);out=[]
    for l in result['levels']:
        for g in l['trade_groups']:
            out.append(dict(time=g['confirmed'][:10]+' 15:00',structural_confirmed=g['confirmed'],frame=str(frame),level=l['level'],side=g['side'],types=g['types']))
    return out, [dict(level=l['level'],pivots=len(l['pivots']),segments=len(l['segments']),signals=len(l['trade_groups'])) for l in result['levels']]

def daily_signals(events):
    out=[]
    for e in events:
        date.fromisoformat(e['day'])
        out.append(dict(time=e['day']+' 15:00',structural_confirmed=e['day'],frame='D',level=None,side=e['side'],types=sorted({t for x in e['evidence'] for t in x['types']}),grade=e['grade']))
    return out

def integrate(events):
    by=defaultdict(list)
    for e in events:by[e['time']].append(e)
    out=[]
    for key,items in sorted(by.items()):
        for side in sorted({x['side'] for x in items}):
            same=[x for x in items if x['side']==side];frames=sorted({x['frame'] for x in same});opposite=any(x['side']!=side for x in items) or any(x.get('grade')=='conflict' for x in same)
            daily='D' in frames;intra=len([f for f in frames if f!='D'])
            label='conflict' if opposite else 'daily_intraday' if daily and intra else 'intraday_multi' if intra>=2 else 'single_frame'
            out.append(dict(time=key,side=side,classification=label,frames=frames,evidence=same))
    return out

def read_csv(path):
    if not path.exists():return None
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
