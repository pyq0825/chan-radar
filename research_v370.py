import json,csv
from pathlib import Path
from dataclasses import asdict
from chan_core_v330 import Bar,Pivot,analyze,merged_bars,fractals,confirmed_pivots,feature_sequence,feature_turn,segments
import v330_market as market
from structure_v370 import latency,reversal_segments,candidate_events,compare,recursive_alternative
ROOT=Path(__file__).resolve().parent

def main():
    site=ROOT/'site';site.mkdir(exist_ok=True);cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);out={}
    for code in market.INDICES:
        f,status=market.load_index(code,cache)
        if f is None:out[code]=dict(status=status,levels=[]);continue
        bars=[Bar(str(t.date()),float(r.high),float(r.low)) for t,r in f.iterrows()];days=[b.time for b in bars];a=analyze(bars,closes=[(str(t.date()),float(r.close)) for t,r in f.iterrows()]);levels=[]
        for l in a['levels']:
            p=l['pivots'];objs=[Pivot(**x) for x in p];alt=reversal_segments(p);strict=l['segments'];cb=lambda start,end,direction:feature_turn(feature_sequence(objs,start,end,direction),direction)
            levels.append(dict(level=l['level'],pivots=p,pivot_delay=latency(p,days),strict=strict,alternative=alt,candidates=candidate_events(p,strict,cb),comparison=compare(strict,alt,days)))
        fx=fractals(merged_bars(bars));fast=[asdict(x) for x in confirmed_pivots(fx,min_gap=3)];fs=segments([Pivot(**x) for x in fast]);out[code]=dict(status=status,levels=levels,fast_pivots=fast,fast_segments=fs,fast_delay=latency(fast,days),strict_base_pivots=len(levels[0]['pivots']),alternative_recursive=recursive_alternative(levels[0]['pivots']))
    (site/'research_v370.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False),encoding='utf8')
    with (site/'research_v370.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['code','level','strict_n','alternative_n','matched_n','strict_delay','alternative_delay','candidate_events']);
        for code,a in out.items():
            for l in a['levels']:
                c=l['comparison'];w.writerow([code,l['level'],c['strict_n'],c['alternative_n'],c['matched_n'],c['strict_delay']['mean'],c['alternative_delay']['mean'],len(l['candidates'])])
if __name__=='__main__':main()
