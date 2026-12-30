import json,csv
from pathlib import Path
from resonance_v340 import analyze_resonance
from chan_core_v330 import Bar,analyze
import v330_market as market
ROOT=Path(__file__).resolve().parent

def main():
    cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);site=ROOT/'site';site.mkdir(exist_ok=True);out={}
    for code in market.INDICES:
        frame,status=market.load_index(code,cache)
        if frame is None:out[code]=dict(status=status,analysis=None,resonance=None);continue
        bars=[dict(day=str(t.date()),high=float(r.high),low=float(r.low)) for t,r in frame.iterrows()]
        a=analyze([Bar(b['day'],b['high'],b['low']) for b in bars],closes=[(str(t.date()),float(r.close)) for t,r in frame.iterrows()])
        out[code]=dict(status=status,analysis=a,resonance=analyze_resonance(a['levels'],bars))
    (site/'research_v340.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False),encoding='utf8')
    with (site/'research_v340.csv').open('w',encoding='utf-8-sig',newline='') as f:
        fields=['code','window','day','side','classification','levels','opposite_levels','higher_trend','aligned','age_span'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for code,d in out.items():
            if d['resonance'] is None:continue
            for window,x in d['resonance']['windows'].items():
                for e in x['events']:w.writerow(dict(code=code,window=window,**{k:e[k] for k in fields[2:]}))
if __name__=='__main__':main()
