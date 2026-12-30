import json,csv,hashlib
from pathlib import Path
from stability_v360 import analyze_index,PERIODS,COSTS,MIN_N
ROOT=Path(__file__).resolve().parent

def main():
    site=ROOT/'site';source=site/'research_v350.json';raw=source.read_bytes();d=json.loads(raw);out={}
    if d.get('cost')!=.002 or 'indices' not in d:raise ValueError('expected V3.5 result schema')
    for code,a in d['indices'].items():out[code]=dict(status=a['status'],**analyze_index(a['rows']))
    result=dict(source_sha256=hashlib.sha256(raw).hexdigest(),periods=PERIODS,costs=COSTS,min_n=MIN_N,indices=out,mode='retrospective_holdout_not_prospective')
    (site/'research_v360.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    fields=['code','cohort','side','horizon','period','cost','n','mean','win','pf','without_best','nonoverlap_n','nonoverlap_mean','nonoverlap_without_best','purged','pending_total']
    with (site/'research_v360.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for code,a in out.items():
            for r in a['summary']:w.writerow(dict(code=code,**r))
if __name__=='__main__':main()
