"""Retrospective fixed-universe study; never imports or changes production scanner."""
import csv,json,sys,os,subprocess,hashlib,re
from pathlib import Path
from statistics import mean,median
from collections import defaultdict
from datetime import date
from chan_core_v330 import Bar,analyze,merged_bars,fractals,confirmed_pivots,momentum_series
from research_v380 import levels_from
from quality_v380 import grade
from backtest_v350 import evaluate,HORIZONS
from interface_v410 import daily_signals,integrate
from research_v420 import candidates
from v330_market import clean,indicators,regime
ROOT=Path(__file__).resolve().parent;START='2024-01-01';END='2026-12-25';GROUPS=('A_official','B_v330','C_v380','D_daily_shadow')
def universe(root=ROOT):
    sets=[]
    for name in ('early','middle','baseline'):
        d=json.loads((root/'site'/f'research_v296_{name}.json').read_text(encoding='utf8'));a=d['common_codes'];
        if not all(isinstance(k,str) and re.fullmatch(r'[036]\d{5}',k) for k in a):raise ValueError('invalid stock code in archive')
        sets.append(set(a))
    codes=sorted(set.intersection(*sets))
    if len(codes)!=89:raise ValueError(f'expected 89 common codes, got {len(codes)}; no automatic expansion')
    return codes

def fingerprint():
    h=hashlib.sha256()
    for name in ('research_v510.py','chan_core_v330.py','research_v380.py','quality_v380.py','structure_v370.py','backtest_v350.py','interface_v410.py','research_v420.py','v330_market.py'):
        h.update((ROOT/name).read_bytes())
    for p in (ROOT/'data/v510_official.csv',ROOT/'data/v510_coverage.csv',ROOT/'site/research_v500_fix1.json'):
        if p.exists():h.update(p.read_bytes())
    return h.hexdigest()
def atomic(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding='utf8');tmp.replace(path)
def parse_bars(df):
    d=clean(df);d=d[(d.date>=START)&(d.date<=END)];return [dict(day=t.date().isoformat(),open=float(o),high=float(h),low=float(l),close=float(c)) for t,o,h,l,c in d[['date','open','high','low','close']].itertuples(index=False,name=None)]
def validate_history(rows):
    if len(rows)<600 or rows[0]['day']>'2024-01-11' or rows[-1]['day']<'2026-12-18':raise ValueError('insufficient date coverage or suspended/new listing')
    return rows

def fetch(code,path):
    import baostock as bs
    import pandas as pd
    login=bs.login()
    if login.error_code!='0':raise RuntimeError(login.error_msg)
    try:
        ex='sh' if code.startswith('6') else 'sz';r=bs.query_history_k_data_plus(ex+'.'+code,'date,open,high,low,close,tradestatus',start_date=START,end_date=END,frequency='d',adjustflag='2');rows=[]
        while r.error_code=='0' and r.next():
            a=r.get_row_data()
            if a[-1]=='1':rows.append(a[:-1])
        if r.error_code!='0':raise RuntimeError(r.error_msg)
    finally:bs.logout()
    df=pd.DataFrame(rows,columns=['date','open','high','low','close']);validate_history(parse_bars(df));df.to_csv(path,index=False)
def load(code):
    import pandas as pd
    cache=ROOT/'data/v510_cache';cache.mkdir(parents=True,exist_ok=True);p=cache/f'{code}.csv';errors=[]
    # Reuse only explicitly qfq-labelled caches; never mix price bases silently.
    for f in (ROOT/'data/v510_daily_qfq'/f'{code}.csv',p):
        if f.exists():
            try:return validate_history(parse_bars(pd.read_csv(f))),str(f.relative_to(ROOT))
            except Exception as e:errors.append(str(e))
    tmp=cache/f'{code}.incoming.csv'
    try:
        tmp.unlink(missing_ok=True);subprocess.run([sys.executable,__file__,'fetch',code,str(tmp)],timeout=55,check=True,capture_output=True,text=True);rows=validate_history(parse_bars(pd.read_csv(tmp)));tmp.replace(p);return rows,'baostock_qfq'
    except Exception as e:raise RuntimeError('; '.join(errors+[str(getattr(e,'stderr',None) or e)[-800:]]))
    finally:tmp.unlink(missing_ok=True)
def is_buy(e):return e['side']=='B' and any(t in ('B2_candidate','B3_candidate') for x in e['evidence'] for t in x['types'])
def events(bars):
    b=[Bar(x['day'],x['high'],x['low']) for x in bars];cl=[(x['day'],x['close']) for x in bars];base=analyze(b,closes=cl)['levels'];fx=fractals(merged_bars(b));hist=momentum_series(cl);p=confirmed_pivots(fx);paths={'baseline':base,'fast':levels_from(confirmed_pivots(fx,min_gap=3),hist),'reversal':levels_from(p,hist,True)[1:]};cal=[x['day'] for x in bars]
    b_events=grade({'baseline':base},cal);c_events=grade(paths,cal);d_events=candidates(integrate(daily_signals(c_events)))
    return {'B_v330':[e for e in b_events if is_buy(e) and e['grade']!='conflict'],'C_v380':[e for e in c_events if is_buy(e)],'D_daily_shadow':[dict(day=e['time'][:10],side='B',types=sorted({t for x in e['evidence'] for t in x['types']}),grade=e['classification']) for e in d_events]}
def official(code):
    p=ROOT/'data/v510_official.csv';q=ROOT/'data/v510_coverage.csv'
    if not p.exists() or not q.exists():return None,None
    def read(f):
        with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
    coverage={date.fromisoformat(x['day']).isoformat() for x in read(q) if x['code']==code and START<=x['day']<=END};signals=[]
    for x in read(p):
        if x['code']!=code or not START<=x['day']<=END:continue
        if x['day'] not in coverage:raise ValueError('official event outside declared coverage')
        if x['type'] not in ('B2','B3'):raise ValueError('official type must be B2 or B3')
        signals.append(dict(day=x['day'],side='B',types=[x['type']]))
    return signals,coverage

def market_frames():
    import pandas as pd
    p=ROOT/'site/research_v500_fix1.json';out={}
    if not p.exists():return out
    for code,a in json.loads(p.read_text(encoding='utf8')).get('indices',{}).items():
        try:out[code]=indicators(pd.DataFrame(a['chart']['bars']).rename(columns={'day':'date'}))
        except Exception:continue
    return out

def worker(code):
    import pandas as pd
    bars,source=load(code);cal={x['day'] for x in bars};ev=events(bars);a,covered=official(code);mf=market_frames();reg={}
    for day in sorted({e['day'] for arr in ev.values() for e in arr}|{e['day'] for e in (a or [])}):
        # Each index uses its own preceding available trading day, not stock row offsets.
        states={k:regime(f,day,f.index) for k,f in mf.items()};reg[day]=states
    sets={k:{e['day'] for e in v} for k,v in ev.items()};comparison=None;trades=[];pending=[]
    if a is not None:
        ev['A_official']=a;matched=covered&cal;aa={e['day'] for e in a}&matched;dd=sets['D_daily_shadow']&matched;comparison=dict(covered=len(matched),both=len(aa&dd),official_only=len(aa-dd),shadow_only=len(dd-aa),neither=len(matched-(aa|dd)))
    for group,items in ev.items():
        scopes={'all':items}
        if covered is not None:scopes['matched']=[e for e in items if e['day'] in covered]
        for scope,ee in scopes.items():
            for h in HORIZONS:
                typed=defaultdict(set)
                for e in ee:
                    if e['day'] in cal:
                        typed[e['day']].update(e.get('types',[]) or [t for x in e.get('evidence',[]) for t in x['types']])
                rr=evaluate(bars,[dict(day=d,side='B') for d in sorted(typed)],h);pending.append(dict(group=group,scope=scope,horizon=h,n=rr['pending']))
                for t in rr['trades']:trades.append(dict(code=code,group=group,scope=scope,horizon=h,types=sorted(typed[t['day']]),environment=reg.get(t['day'],{}),**t))
    return dict(status='ok',source=source,bars=len(bars),first=bars[0]['day'],last=bars[-1]['day'],official_status='available_attested' if covered is not None else 'waiting_for_exports',comparison=comparison,signals={k:len({e['day'] for e in arr}) for k,arr in ev.items()},trades=trades,pending=pending)
def stats(ts):
    v=[t['net'] for t in ts];loss=sum(x for x in v if x<0);by=defaultdict(list)
    for t in ts:by[t['code']].append(t['net'])
    best=max(by,key=lambda k:sum(by[k])) if by else None;rest=[x for t in ts if t['code']!=best for x in [t['net']]];non=[];last={}
    for t in sorted(ts,key=lambda x:(x['code'],x['entry'])):
        if t['entry']>last.get(t['code'],''):non.append(t);last[t['code']]=t['exit']
    return dict(n=len(v),stocks=len(by),mean=mean(v) if v else None,median=median(v) if v else None,win=100*sum(x>0 for x in v)/len(v) if v else None,pf=sum(x for x in v if x>0)/-loss if loss else None,worst_dd=min(t['drawdown'] for t in ts) if ts else None,without_best=mean(sorted(v)[:-1]) if len(v)>1 else None,without_top_stock=mean(rest) if rest else None,top_stock=best,nonoverlap_n=len(non),nonoverlap_mean=mean(t['net'] for t in non) if non else None)
def summarize(results):
    trades=[t for a in results.values() if a.get('status')=='ok' for t in a['trades']];out=[]
    for g in GROUPS:
        for scope in ('all','matched'):
            for h in HORIZONS:
                base=[t for t in trades if t['group']==g and t['scope']==scope and t['horizon']==h]
                for period in ('all','2024','2025','2026'):
                    for kind in ('all','B2','B3'):
                        x=[t for t in base if (period=='all' or t['day'].startswith(period)) and (kind=='all' or any(z.startswith(kind) for z in t['types']))];out.append(dict(group=g,scope=scope,horizon=h,period=period,kind=kind,**stats(x)))
    return out

def main():
    codes=universe();fp=fingerprint();site=ROOT/'site';p=site/'research_v510.json';prior={}
    if p.exists():
        old=json.loads(p.read_text());
        if old.get('fingerprint')!=fp:raise RuntimeError('Input or algorithm changed; archive old V5.1 JSON before starting a new run')
        prior=old.get('stocks',{})
    budget=max(1,min(10,int(os.getenv('V510_BATCH','10'))));todo=[c for c in codes if c not in prior]+[c for c in codes if c in prior and prior[c].get('status')!='ok'];todo=todo[:budget]
    def save():
        groups=summarize(prior);result=dict(production='V2.8.1_UNCHANGED',decision='DO_NOT_PROMOTE',mode='daily_retrospective',fingerprint=fp,universe=codes,stocks=prior,summary=groups,progress=dict(target=len(codes),attempted=len(prior),ok=sum(x.get('status')=='ok' for x in prior.values()),remaining=len(codes)-sum(x.get('status')=='ok' for x in prior.values())));atomic(p,result)
        with (site/'research_v510.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(groups[0]));w.writeheader();w.writerows(groups)
    for c in todo:
        try:
            r=subprocess.run([sys.executable,__file__,'worker',c],timeout=120,check=True,capture_output=True,text=True);prior[c]=json.loads(r.stdout.splitlines()[-1])
        except Exception as e:prior[c]=dict(status='failed',error=str(getattr(e,'stderr',None) or e)[-1200:])
        save()
    save()
if __name__=='__main__':
    if len(sys.argv)==1:main()
    elif sys.argv[2] in universe():
        if sys.argv[1]=='fetch':fetch(sys.argv[2],Path(sys.argv[3]))
        elif sys.argv[1]=='worker':print(json.dumps(worker(sys.argv[2]),ensure_ascii=False,allow_nan=False))
