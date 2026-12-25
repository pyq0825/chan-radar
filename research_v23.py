import json,os
from pathlib import Path
import pandas as pd
import research_v22 as r
import research_v20 as prev
from engine_v23 import PROFILES,update
# Fixed, predeclared independent code pool, not selected by historic results.
HOLDOUT='600000 600009 600010 600011 600015 600016 600018 600019 600028 600029 600030 600031 600048 600050 600104 600111 600115 600150 600196 600276 600309 600362 600406 600426 600438 600519 600547 600585 600690 600809 600837 600887 600893 601088 601166 601288 601318 601328 601601 601628 601668 601688 601857 601888 601899 000001 000002 000333 000651 300750'.split()

def event_keys(x):
    return {k:sorted((e['signal'],e['confirm_time'],round(e['cost'],6)) for e in v['events']) for k,v in x['variants'].items()}

def evaluate(d,m,days,calendar):
    x=r.evaluate(d,m,days,calendar); x["variants"].pop("baseline",None)
    # Prefix audit: identical starting observation date, remove last session.
    end=pd.Timestamp(calendar[-2]); a=r.evaluate(d[d.date<=end],m[m.time<end+pd.Timedelta(days=1)],days-1,calendar[:-1]); a["variants"].pop("baseline",None); expected=event_keys(a); actual=event_keys(x)
    actual={k:[e for e in v if e[1][:10]<=str(end.date())] for k,v in actual.items()}
    x['prefix_audit']={k:actual[k]==expected[k] for k in expected}
    return x

def run():
    p=Path('site/research_v20.json'); prior=p.read_bytes() if p.exists() else None
    old_eval=prev.evaluate; old_profiles=r.PROFILES; old_update=r.update; old_pool=prev.old.POOL
    r.PROFILES=dict(PROFILES,baseline=PROFILES["A"]); r.update=update; prev.evaluate=evaluate
    pool=os.getenv('RESEARCH_POOL','original')
    if pool=='holdout':prev.old.POOL={code:code for code in HOLDOUT}
    try:
        prev.run(); data=json.loads(p.read_text());data['pool_mode']=pool;Path('site/research_v23.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    finally:
        prev.evaluate=old_eval;r.PROFILES=old_profiles;r.update=old_update;prev.old.POOL=old_pool
        if prior is None:p.unlink(missing_ok=True)
        else:p.write_bytes(prior)
if __name__=='__main__':run()
