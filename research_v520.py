import json,csv,hashlib
from pathlib import Path
from research_v510 import stats
GROUPS=['A_official','B_v330','C_v380','D_daily_shadow']
def analyze(doc):
    stocks=doc['stocks']; universe=doc['universe']; rows=[]
    for scope in ['all','matched']:
        for h in [5,10,20]:
            groups={g:{} for g in GROUPS}
            for code in universe:
                s=stocks.get(code,{})
                if s.get('status')!='ok':continue
                for t in s['trades']:
                    if t['scope']==scope and t['horizon']==h and t['group'] in groups:
                        groups[t['group']][(code,t['day'])]=t
            for a,b in [(GROUPS[1],GROUPS[2]),(GROUPS[2],GROUPS[3]),(GROUPS[1],GROUPS[3]),(GROUPS[0],GROUPS[3])]:
                if a==GROUPS[0] and scope!='matched':continue
                if a==GROUPS[0] and not any(s.get('official_status')=='available_attested' and (s.get('comparison') or {}).get('covered',0)>0 for s in stocks.values()):continue
                x,y=groups[a],groups[b]
                for label,keys,source in [('common',x.keys()&y.keys(),x),('left_only',x.keys()-y.keys(),x),('right_only',y.keys()-x.keys(),y)]:
                    ts=[source[k] for k in sorted(keys)]
                    for year in ['all','2024','2025','2026']:
                        for kind in ['all','B2','B3']:
                            subset=[t for t in ts if (year=='all' or t['day'].startswith(year)) and (kind=='all' or any(z.startswith(kind) for z in t['types']))]
                            rows.append(dict(left=a,right=b,scope=scope,horizon=h,cohort=label,year=year,kind=kind,**stats(subset)))
    return dict(decision='DO_NOT_PROMOTE',production='V2.8.1_UNCHANGED',progress=doc['progress'],failed=[dict(code=c,error=s.get('error','')) for c,s in stocks.items() if s.get('status')=='failed'],official_available=sum(s.get('official_status')=='available_attested' and (s.get('comparison') or {}).get('covered',0)>0 for s in stocks.values()),rows=rows)
def main():
    p=Path('site/research_v510.json'); raw=p.read_bytes(); result=analyze(json.loads(raw));result['source_sha256']=hashlib.sha256(raw).hexdigest(); Path('site/research_v520.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False)); rows=result['rows'];
    with open('site/research_v520.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
