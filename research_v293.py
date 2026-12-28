"""V2.9.3: preserve confirmation-time counter and isolate each experiment result."""
import os,json,csv,io
from pathlib import Path
from functools import wraps

GROUPS=('structure','time','cost','all')

def freeze_counter(update):
    @wraps(update)
    def wrapped(t,g,p,seed=False):
        before=t.get('confirm_time');count=t.get('bars',0)
        update(t,g,p,seed=seed)
        if before:
            # Original updater increments before checking confirmed state.
            # Restore counter, but retain all status changes (including invalidation).
            t['bars']=count
        elif t.get('confirm_time'):
            if not 0<t['bars']<=p['limit']:
                raise ValueError('Confirmation count outside configured window')
            t['confirm_bars']=t['bars']
    return wrapped

def validate(result):
    params=result['params'];details=result['details']
    if not result.get('success'):raise ValueError('No successful stocks')
    for t in details:
        n=t['bars'];limit=params[t['profile']]['limit']
        if not isinstance(n,(int,float)) or not 0<n<=limit:raise ValueError('Invalid confirmation count: '+str(t))
    for r in result['rows']:
        q=r.get('avg_bars')
        if q is not None and not 0<q<=r['limit']:raise ValueError('Invalid mean confirmation count')

def run():
    import research_v292 as base
    group=os.getenv('EXPERIMENT_GROUP','time')
    if group not in GROUPS:raise ValueError('Unknown experiment group')
    site=Path('site');oldjson=site/'research_v292.json';oldcsv=site/'research_v292.csv';prior={p:p.read_bytes() if p.exists() else None for p in (oldjson,oldcsv)}
    original=base.update;base.update=freeze_counter(original)
    try:
        os.environ['EXPERIMENT_GROUP']=group
        base.run()
        result=json.loads(oldjson.read_text(encoding='utf-8'));validate(result)
        if result['group']!=group:raise ValueError('Wrong experiment result')
        result['version']='2.9.3';result['counter']='bars at first confirmation, frozen thereafter'
        payload=json.dumps(result,ensure_ascii=False,allow_nan=False)
        csv_payload=oldcsv.read_bytes()
        # Keep each group and cutoff independently; latest per group gets a short alias.
        day=str(result['market_date'])[:10];window=int(result['window']);stem=f'research_v293_{group}_{day}_{window}'
        for name in (stem,f'research_v293_{group}'):
            (site/(name+'.json')).write_text(payload,encoding='utf-8');(site/(name+'.csv')).write_bytes(csv_payload)
        page=(site/'research_v292.html').read_text(encoding='utf-8').replace('V2.9.2','V2.9.3')
        page=page.replace('research_v292.csv','research_v293_structure.csv').replace("fetch('research_v292.json'", "fetch('research_v293_'+group+'.json'")
        page=page.replace('<script>','<script>const group=new URLSearchParams(location.search).get("group")||"structure";')
        page=page.replace('<p id="meta">','<nav><a href="?group=structure">结构实验</a> | <a href="?group=time">期限实验</a> | <a href="?group=cost">成本实验</a> | <a href="?group=all">全部实验</a></nav><p id="meta">')
        page=page.replace('download>','id="download" download>',1).replace('const q=id=>','document.getElementById("download").href="research_v293_"+group+".csv";const q=id=>',1)
        (site/'research_v293.html').write_text(page,encoding='utf-8')
    finally:
        base.update=original
        for p,v in prior.items():
            if v is None:p.unlink(missing_ok=True)
            else:p.write_bytes(v)
if __name__=='__main__':run()
