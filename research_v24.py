import json,os
from pathlib import Path
import pandas as pd
import research_v23 as v23
from engine_v24 import simulate,STRATEGIES

def run():
    original=v23.evaluate
    def evaluate(d,m,days,calendar):
        x=original(d,m,days,calendar)
        tracks=x['variants']['A']['tracks']; x['exits']=[]
        for t in tracks:
            if t.get('confirm_time'):
                x['exits'].append(dict(signal=t['signal'],confirm_time=t['confirm_time'],invalid=t['invalid'],strategies=simulate(d,t,calendar)))
        return x
    p=Path('site/research_v23.json'); prior=p.read_bytes() if p.exists() else None
    v23.evaluate=evaluate
    try:
        v23.run(); data=json.loads(p.read_text()); rows=[e for s in data['stocks'] for e in s['exits']]; common=[e for e in rows if all(e['strategies'].get(k,{}).get('status')=='closed' for k in STRATEGIES)]
        data['summary']={k:dict(total=len(rows),closed=sum(e['strategies'].get(k,{}).get('status')=='closed' for e in rows),common=len(common),mean=sum(e['strategies'][k]['net'] for e in common)/len(common) if common else None,positive=sum(e['strategies'][k]['net']>0 for e in common)/len(common)*100 if common else None,drawdown=sum(e['strategies'][k]['drawdown'] for e in common)/len(common) if common else None) for k in STRATEGIES}
        Path('site/research_v24.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    finally:
        v23.evaluate=original
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
