import json
from pathlib import Path
import research_v24 as old
from engine_v241 import ALL,simulate

def run():
    p=Path('site/research_v24.json'); prior=p.read_bytes() if p.exists() else None; a,b=old.simulate,old.STRATEGIES;old.simulate=simulate;old.STRATEGIES=ALL
    try:
        old.run();d=json.loads(p.read_text());
        for k,v in d['summary'].items():
            rows=[e['strategies'].get(k,{}) for s in d['stocks'] for e in s['exits']];v['time_cap']=sum(x.get('reason')=='time_cap' for x in rows);v['triggered']=sum(x.get('status')=='closed' and x.get('reason')!='time_cap' for x in rows)
        Path('site/research_v241.json').write_text(json.dumps(d,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    finally:
        old.simulate=a;old.STRATEGIES=b
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
