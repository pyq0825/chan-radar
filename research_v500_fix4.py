import json,sys,subprocess,os
from market_v500_fix4 import ROOT,CODES,worker,atomic_json
if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(worker(sys.argv[2],int(sys.argv[3])),ensure_ascii=False,allow_nan=False))
    else:
        out={};pages=max(0,min(50,int(os.getenv('FIX4_PAGES','12'))))
        for code in CODES:
            try:
                r=subprocess.run([sys.executable,__file__,'worker',code,str(pages)],timeout=600,check=True,capture_output=True,text=True);out[code]=json.loads(r.stdout.splitlines()[-1])
            except Exception as e:out[code]=dict(status='worker_failed',errors=[str(getattr(e,'stderr',None) or e)[-1000:]])
            atomic_json(ROOT/'site/research_v500_fix4.json',dict(production='V2.8.1_UNCHANGED',decision='DO_NOT_PROMOTE',indices=out))
