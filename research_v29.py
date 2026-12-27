import os,json,csv
from pathlib import Path
from engine_v29 import simulate,stats,HORIZONS,STRATEGIES

def bars(df,key):
    return [[str(r[key]),*[float(r[k]) for k in ('open','high','low','close','volume')]] for _,r in df.iterrows()]

def run():
    import research_v23 as old
    from engine_v28 import analyze
    from radar_v281 import joint
    original=old.evaluate;p=Path('site/research_v23.json');prior=p.read_bytes() if p.exists() else None
    fee=float(os.getenv('RESEARCH_FEE','0.001'));slip=float(os.getenv('RESEARCH_SLIP','0.001'))
    if not 0<=fee<=.02 or not 0<=slip<=.02:raise ValueError('invalid cost')
    def evaluate(d,m,days,calendar):
        x=original(d,m,days,calendar);db=bars(d,'date');mb=bars(m,'time');de=analyze(db)['events'];me=analyze(mb)['events'];je=joint(de,me);x['v29']=[]
        for path in ('A','B','C'):
            if not x['prefix_audit'].get(path):continue
            seen=set()
            for t in x['variants'][path]['tracks']:
                if not t.get('confirm_time'):continue
                key=(t['signal'],t['confirm_time'],t['invalid'],t.get('buy_date'))
                if key in seen:continue
                seen.add(key);x['v29'].append(dict(path=path,signal=t['signal'],confirm=t['confirm_time'],origin=t.get('origin'),invalid=t['invalid'],**simulate(db,calendar,t,de,je,fee,slip)))
        return x
    old.evaluate=evaluate;os.environ['RESEARCH_POOL']='holdout'
    try:
        old.run();d=json.loads(p.read_text());rows=[dict(code=s['code'],**e) for s in d['stocks'] for e in s.get('v29',[])];summary=[];exits=[]
        for path in ('A','B','C'):
            for signal in ('\u4e8c\u4e70','\u4e09\u4e70'):
                group=[e for e in rows if e['path']==path and e['signal']==signal];common=[e for e in group if all(e['exits'][k] is not None for k in STRATEGIES)]
                for n in HORIZONS:
                    v=[e['horizons'][str(n)] for e in group if str(n) in e['horizons']];summary.append(dict(path=path,signal=signal,days=n,total=len(group),**stats([z['net'] for z in v]),mfe=stats([z['mfe'] for z in v])['mean'],mae=stats([z['mae'] for z in v])['mean'],invalid=100*sum(z['invalid'] for z in v)/len(v) if v else None))
                for k in STRATEGIES:exits.append(dict(path=path,signal=signal,strategy=k,total=len(group),closed=sum(e['exits'][k] is not None for e in group),**stats([e['exits'][k]['net'] for e in common])))
        result=dict(market_date=d.get('market_date'),window=d.get('window'),pool='fixed50',success=len(d['stocks']),errors=d['errors'],fee=fee,slip=slip,rows=rows,summary=summary,exits=exits,audit=[dict(code=s['code'],audit=s.get('prefix_audit')) for s in d['stocks']]);Path('site/research_v29.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        with open('site/research_v29.csv','w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['code','path','signal','confirm','entry','horizon','net_pct','mfe_pct','mae_pct','invalid']);
            for e in rows:
                for n,v in e['horizons'].items():w.writerow([e['code'],e['path'],e['signal'],e['confirm'],e['entry'],n,v['net'],v['mfe'],v['mae'],v['invalid']])
    finally:
        old.evaluate=original
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
