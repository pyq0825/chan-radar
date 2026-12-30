import csv,json,hashlib
from pathlib import Path
from datetime import datetime,timezone,date
from gate_v400 import POLICY,INDICES,historical,compare_exports,future_gate
ROOT=Path(__file__).resolve().parent
CORE=('chan_core_v330.py','v330_market.py','backtest_v350.py','structure_v370.py','quality_v380.py','research_v380.py','gate_v400.py','research_v400.py')
def digest(b):return hashlib.sha256(b).hexdigest()
def readcsv(p):
    if not p.exists():return None
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
    site=ROOT/'site';data=ROOT/'data';source=site/'research_v380.json';raw=source.read_bytes();old=json.loads(raw);hashes={k:digest((ROOT/k).read_bytes()) for k in CORE};mp=site/'freeze_v400.json'
    if mp.exists():manifest=json.loads(mp.read_text())
    else:
        manifest=dict(frozen_on=datetime.now(timezone.utc).date().isoformat(),policy=POLICY,hashes=hashes,source_sha256=digest(raw));manifest['freeze_id']=digest(json.dumps(manifest,sort_keys=True).encode());mp.write_text(json.dumps(manifest,indent=2),encoding='utf8')
    intact=manifest['freeze_id']==digest(json.dumps({k:v for k,v in manifest.items() if k!='freeze_id'},sort_keys=True).encode()) and manifest['hashes']==hashes and manifest['policy']==POLICY and manifest['source_sha256']==digest(raw)
    # No new scan or writes to existing daily selection outputs.
    official=readcsv(data/'v400_official.csv');shadow=readcsv(data/'v400_shadow.csv');coverage=readcsv(data/'v400_coverage.csv');comparison=compare_exports(official,shadow,coverage)
    fp=data/'v400_future.json';future=json.loads(fp.read_text()) if fp.exists() else None
    result=dict(mode='shadow_evaluation_only',production='V2.8.1_UNCHANGED',decision='DO_NOT_PROMOTE',freeze=manifest,freeze_intact=intact,comparison=comparison,indices={})
    for code in INDICES:
        a=old.get(code,{});h=historical(a.get('summary',[]));f=future_gate(future,manifest,code) if intact else dict(status='freeze_mismatch',n=0)
        result['indices'][code]=dict(source_status=a.get('status','missing'),historical=h,future=f)
    (site/'research_v400.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    with (site/'research_v400.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['code','period','n','mean','without_best','passed','future_status','decision'])
        for code,a in result['indices'].items():
            for period,r in a['historical']['periods'].items():w.writerow([code,period,r['n'],r['mean'],r['without_best'],r['passed'],a['future']['status'],result['decision']])
if __name__=='__main__':main()
