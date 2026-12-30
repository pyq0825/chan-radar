import json,csv
from pathlib import Path
from dataclasses import asdict
from chan_core_v330 import Bar,Pivot,analyze,merged_bars,fractals,confirmed_pivots,segments,structures,momentum_series,movement_analysis,trade_points
import v330_market as market
from structure_v370 import recursive_alternative
from backtest_v350 import evaluate,HORIZONS
from quality_v380 import grade,lifecycle
ROOT=Path(__file__).resolve().parent

def levels_from(p,hist,alternative=False):
    out=[]
    if alternative:
        rec=recursive_alternative([asdict(x) for x in p]);
    for n in range(3):
        base=structures(p);m=movement_analysis(base['strokes'],hist);out.append(dict(level=n,**trade_points(base['strokes'],m)))
        if alternative:
            seg=rec[n]['segments'];chain=[]
            for x in seg:
                if chain and x['start']!=chain[-1]['end']:break
                chain.append(x)
            p=[]
            if chain:
                a=chain[0];p=[Pivot('bottom' if a['direction']=='up' else 'top',a['start_price'],0,a['start'],a['confirmed'])]
                p.extend(Pivot('top' if x['direction']=='up' else 'bottom',x['end_price'],j,x['end'],x['confirmed']) for j,x in enumerate(chain,1))
        else:
            seg=segments(p);old=p;p=[]
            if seg:
                a=old[seg[0]['start_pos']];p=[Pivot(a.kind,a.price,0,a.time,seg[0]['confirmed'])]
                for j,x in enumerate(seg,1):
                    b=old[x['end_pos']];p.append(Pivot(b.kind,b.price,j,b.time,x['confirmed']))
    return out

def main():
    site=ROOT/'site';cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);out={};archive=site/'research_v370.json';prior=json.loads(archive.read_text()) if archive.exists() else {}
    for code in market.INDICES:
        f,status=market.load_index(code,cache)
        if f is None:out[code]=dict(status=status,events=[],summary=[],lifecycle=None);continue
        bars=[dict(day=str(t.date()),open=float(r.open),high=float(r.high),low=float(r.low),close=float(r.close)) for t,r in f.iterrows()];b=[Bar(x['day'],x['high'],x['low']) for x in bars];cl=[(x['day'],x['close']) for x in bars];hist=momentum_series(cl);a=analyze(b,closes=cl);fx=fractals(merged_bars(b));p=confirmed_pivots(fx)
        # Alternative path shares base level; omit duplicate Level 0 evidence to avoid false agreement.
        paths={'baseline':a['levels'],'fast':levels_from(confirmed_pivots(fx,min_gap=3),hist),'reversal':levels_from(p,hist,True)[1:]};events=grade(paths,[x['day'] for x in bars]);cohorts={'all':events,'filtered':[x for x in events if x['grade']!='conflict']}
        for k in ('A','B','C','conflict'):cohorts[k]=[x for x in events if x['grade']==k]
        for k in ('0_10','11_30','31_plus'):cohorts['delay_'+k]=[x for x in events if x['delay_band']==k]
        for k,l in paths.items():cohorts[k]=[dict(day=g['confirmed'],side=g['side']) for x in l for g in x['trade_groups']]
        summary=[dict(cohort=k,side=s,horizon=h,**evaluate(bars,[e for e in v if e['side']==s],h)) for k,v in cohorts.items() for s in ('B','S') for h in HORIZONS];old=prior.get(code,{}).get('levels',[]);out[code]=dict(status=status,events=events,summary=summary,lifecycle=[dict(level=x['level'],**lifecycle(x['candidates'])) for x in old] if old else None,structure_comparison=old[0]['comparison'] if old else None)
    (site/'research_v380.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False),encoding='utf8');fields=['code','cohort','side','horizon','n','pending','mean','win','pf','mean_dd','worst_dd']
    with (site/'research_v380.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for code,a in out.items():
            for r in a['summary']:w.writerow(dict(code=code,**{k:r[k] for k in fields[1:]}))
if __name__=='__main__':main()
