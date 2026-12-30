import json,csv
from pathlib import Path
from chan_core_v330 import Bar,analyze
import v330_market as market
from resonance_v340 import analyze_resonance
from backtest_v350 import study,COST
ROOT=Path(__file__).resolve().parent

def main():
    site=ROOT/'site';site.mkdir(exist_ok=True);cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);out={}
    for code in market.INDICES:
        f,status=market.load_index(code,cache)
        if f is None:out[code]=dict(status=status,rows=[]);continue
        bars=[dict(day=str(t.date()),open=float(r.open),high=float(r.high),low=float(r.low),close=float(r.close)) for t,r in f.iterrows()]
        a=analyze([Bar(b['day'],b['high'],b['low']) for b in bars],closes=[(b['day'],b['close']) for b in bars]);r=analyze_resonance(a['levels'],bars)
        out[code]=dict(status=status,rows=study(bars,a,r))
    (site/'research_v350.json').write_text(json.dumps(dict(cost=COST,indices=out),ensure_ascii=False,allow_nan=False),encoding='utf8')
    fields=['code','cohort','side','horizon','n','pending','mean','win','pf','mean_dd','worst_dd']
    with (site/'research_v350.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for code,d in out.items():
            for r in d['rows']:w.writerow(dict(code=code,**{k:r[k] for k in fields[1:]}))
if __name__=='__main__':main()
