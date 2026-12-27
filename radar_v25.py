import json, math
from pathlib import Path
import pandas as pd

def chart(d):
    from engine_v20 import structures
    g=d.tail(320).reset_index(drop=True); s=structures(g)
    time='time' if 'time' in g else 'date'; dif=g.close.ewm(span=12,adjust=False).mean()-g.close.ewm(span=26,adjust=False).mean(); dea=dif.ewm(span=9,adjust=False).mean()
    bars=[[str(r[time]),*[float(r[k]) for k in ('open','high','low','close','volume')],float(dif.iloc[i]),float(dea.iloc[i])] for i,r in g.iterrows()]
    return dict(bars=bars,pens=[dict(i=int(p['i']),price=float(p['price']),t=p['t']) for p in s['stable']],zones=[dict(start=int(z['start']),end=int(z['end']),zd=float(z['zd']),zg=float(z['zg'])) for z in s['zones']])

def decorate(r):
    r=dict(r); p=float(r['price']); low=float(r['origin']); invalid=float(r['invalid']);r['distance']=100*(p/low-1) if low>0 else None;r['risk_distance']=100*(p/invalid-1) if invalid>0 else None;r['current']='below_boundary' if p<=invalid else 'above_boundary';return r

def run():
    import radar_v241 as old
    import research_v22 as r
    fetch=r.b.fetch; captured={}; failures={}
    def capture(code,freq,*a,**kw):
        d=fetch(code,freq,*a,**kw)
        try:captured.setdefault(code.split('.')[-1],{})[str(freq)]=chart(d)
        except Exception as e:failures.setdefault(code.split('.')[-1],{})[str(freq)]=str(e)
        return d
    r.b.fetch=capture
    try:old.run()
    finally:r.b.fetch=fetch
    data=json.loads(Path('site/radar_v241.json').read_text());data['rows']=[decorate(x) for x in data['rows']]; keep={x['code'] for x in data['rows']}|{x['code'] for x in data['stocks'] if x['watch'] or x['sell']};data['charts']={k:v for k,v in captured.items() if k in keep};data['chart_errors']=failures;Path('site/radar_v25.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8')
if __name__=='__main__':run()
