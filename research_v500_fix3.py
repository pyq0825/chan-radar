import json,sys,subprocess,os
from pathlib import Path
from market_v500_fix3 import ROOT,CODES,backfill,atomic_json

def main():
    out={};budget=max(0,min(36,int(os.getenv('FIX3_MONTH_BUDGET','8'))))
    for code in CODES:
        try:
            r=subprocess.run([sys.executable,__file__,'worker',code,str(budget)],timeout=460,check=True,capture_output=True,text=True);out[code]=json.loads(r.stdout.splitlines()[-1])
        except Exception as e:
            p=ROOT/'data/v500_fix3_cache'/f'{code}.json';out[code]=json.loads(p.read_text()) if p.exists() else {};out[code]['worker_error']=str(getattr(e,'stderr',None) or e)[-1000:]
        atomic_json(ROOT/'site/research_v500_fix3.json',dict(production='V2.8.1_UNCHANGED',decision='DO_NOT_PROMOTE',indices=out))
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[2] in CODES:print(json.dumps(backfill(sys.argv[2],int(sys.argv[3])),ensure_ascii=False))
    else:main()
