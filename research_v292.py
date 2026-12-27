import os,json,csv
from pathlib import Path
from collections import Counter
from statistics import mean
from engine_v292 import profiles,update
from engine_v29 import simulate
from research_v29 import bars
from engine_v291 import diagnose

def run():
    import research_v23 as old
    import research_v22 as r
    group=os.getenv('EXPERIMENT_GROUP','structure');params=profiles(group);original=old.evaluate;p=Path('site/research_v23.json');prior=p.read_bytes() if p.exists() else None
    def evaluate(d,m,days,calendar):
        prevp,prevu=r.PROFILES,r.update;r.PROFILES=params;r.update=update
        try:x=original(d,m,days,calendar)
        finally:r.PROFILES=prevp;r.update=prevu
        db=bars(d,'date');out={}
        for k,v in x['variants'].items():
            tracks=v['tracks'];audit=x['prefix_audit'][k];z=diagnose(tracks);z['audit']=audit;z['trades']=[]
            for t in tracks:
                if audit and t.get('confirm_time'):
                    a=simulate(db,calendar,t);z['trades'].append(dict(signal=t['signal'],confirm=t['confirm_time'],cost=100*(t['confirm_price']/t['origin']-1),bars=t['bars'],horizons=a['horizons']))
            out[k]=z
        x['v292']=out;return x
    old.evaluate=evaluate;os.environ['RESEARCH_POOL']='holdout'
    try:
        old.run();d=json.loads(p.read_text());rows=[];details=[];checks=[]
        for k,pf in params.items():
            zz=[s['v292'][k] for s in d['stocks']];tr=[dict(code=s['code'],profile=k,**t) for s in d['stocks'] for t in s['v292'][k]['trades']];details+=tr
            c=Counter();a=Counter();states=Counter()
            for z in zz:c.update(z['checks']);a.update(z['affected']);states.update(z['status'])
            for reason,n in c.items():checks.append(dict(profile=k,reason=reason,count=n,affected=a[reason]))
            for signal in ('all','\u4e8c\u4e70','\u4e09\u4e70'):
                tt=[t for t in tr if signal=='all' or t['signal']==signal];avg=lambda xs:mean(xs) if xs else None
                row=dict(profile=k,signal=signal,mode=pf['mode'],cost=pf['cost'],limit=pf['limit'],confirmed=len(tt),avg_cost=avg([t['cost'] for t in tt]),avg_bars=avg([t['bars'] for t in tt]),audit_fail=sum(not z['audit'] for z in zz))
                if signal=='all':row.update(candidates=sum(z['candidates'] for z in zz),waiting=sum(z['waiting'] for z in zz),raw_confirmed=sum(z['confirmed'] for z in zz),states=dict(states))
                for n in (5,10,20):
                    v=[t['horizons'][str(n)] for t in tt if str(n) in t['horizons']];row.update({f'n{n}':len(v),f'net{n}':avg([x['net'] for x in v]),f'mae{n}':avg([x['mae'] for x in v]),f'invalid{n}':avg([100*x['invalid'] for x in v])})
                rows.append(row)
        result=dict(market_date=d.get('market_date'),window=d.get('window'),success=len(d['stocks']),errors=d['errors'],group=group,params=params,rows=rows,checks=checks,details=details)
        Path('site/research_v292.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        with open('site/research_v292.csv','w',encoding='utf-8-sig',newline='') as f:
            fields=list(dict.fromkeys(k for row in rows for k in row));w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    finally:
        old.evaluate=original
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
