import json,os,csv
from pathlib import Path
from research_v29 import bars
from engine_v291 import diagnose,experiment,summarize

def run():
    import research_v23 as old
    from engine_v28 import analyze
    from radar_v281 import joint
    original=old.evaluate;p=Path('site/research_v23.json');prior=p.read_bytes() if p.exists() else None
    fee=float(os.getenv('RESEARCH_FEE','0.001'));slip=float(os.getenv('RESEARCH_SLIP','0.001'))
    if not 0<=fee<=.02 or not 0<=slip<=.02:raise ValueError('invalid cost')
    def evaluate(d,m,days,calendar):
        x=original(d,m,days,calendar);db=bars(d,'date');mb=bars(m,'time');de=analyze(db)['events'];me=analyze(mb)['events'];je=joint(de,me);x['diagnostics291']={};x['trades291']=[]
        for path in ('A','B','C'):
            tracks=x['variants'][path]['tracks'];x['diagnostics291'][path]=diagnose(tracks)
            if not x['prefix_audit'].get(path):continue
            seen=set()
            for t in tracks:
                if not t.get('confirm_time'):continue
                key=(t['signal'],t['confirm_time'],t['invalid'],t.get('buy_date'))
                if key in seen:continue
                seen.add(key);x['trades291'].append(dict(path=path,signal=t['signal'],confirm=t['confirm_time'],exits=experiment(db,calendar,t,de,je,fee,slip)))
        return x
    old.evaluate=evaluate;os.environ['RESEARCH_POOL']='holdout'
    try:
        old.run();d=json.loads(p.read_text());rows=[dict(code=s['code'],**e) for s in d['stocks'] for e in s.get('trades291',[])];diag=[]
        from collections import Counter
        for path in ('A','B','C'):
            v=[s['diagnostics291'][path] for s in d['stocks'] if 'diagnostics291' in s];a={k:sum(x[k] for x in v) for k in ('candidates','confirmed','waiting')}
            for k in ('status','checks','affected'):
                c=Counter()
                for x in v:c.update(x[k])
                a[k]=dict(c)
            diag.append(dict(path=path,**a))
        summary=[dict(path=path,signal=signal,**v) for path in ('A','B','C') for signal in ('\u4e8c\u4e70','\u4e09\u4e70') for v in summarize([e for e in rows if e['path']==path and e['signal']==signal])]
        result=dict(market_date=d.get('market_date'),window=d.get('window'),success=len(d['stocks']),errors=d['errors'],fee=fee,slip=slip,diagnostics=diag,summary=summary,rows=rows,audit=[dict(code=s['code'],audit=s.get('prefix_audit')) for s in d['stocks']]);Path('site/research_v291.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        with open('site/research_v291.csv','w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['code','path','signal','confirm','strategy','exit','reason','days','net','mdd','mfe','mae','giveback','after5'])
            for e in rows:
                for k,v in e['exits'].items():w.writerow([e['code'],e['path'],e['signal'],e['confirm'],k]+[(v or {}).get(j) for j in ('exit','reason','days','net','mdd','mfe','mae','giveback','after5')])
    finally:
        old.evaluate=original
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
