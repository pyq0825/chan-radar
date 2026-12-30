import csv,json,sys,subprocess,statistics as st, math
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
PERIODS=('baseline','middle','early')
PROFILES=('A0','A02','A03','A04','C03','C06')
INDICES={'000001.SH':'sh.000001','000300.SH':'sh.000300','399006.SZ':'sz.399006','000985.SH':'sh.000985'}
POSITIONS={1:'10d',2:'20d',4:'S1',5:'S2',13:'profit5',14:'profit10',15:'profit15',16:'ATR2'}

def clean(d):
    d=d.rename(columns={'datetime':'date','\u65e5\u671f':'date','\u5f00\u76d8':'open','\u6700\u9ad8':'high','\u6700\u4f4e':'low','\u6536\u76d8':'close','\u5f00\u76d8\u4ef7':'open','\u6700\u9ad8\u4ef7':'high','\u6700\u4f4e\u4ef7':'low','\u6536\u76d8\u4ef7':'close'})
    d=d[['date','open','high','low','close']].copy();d['date']=pd.to_datetime(d.date.astype(str),errors='raise').dt.normalize()
    for k in ('open','high','low','close'):d[k]=pd.to_numeric(d[k],errors='raise')
    if d.empty or d.date.duplicated().any() or not d.iloc[:,1:].map(math.isfinite).all().all() or (d.iloc[:,1:]<=0).any().any() or (d.high<d[['open','close','low']].max(axis=1)).any() or (d.low>d[['open','close','high']].min(axis=1)).any():raise ValueError('invalid index OHLC: rows=%s duplicate_dates=%s invalid_prices=%s' % (len(d),int(d.date.duplicated().sum()),int((~d.iloc[:,1:].map(math.isfinite)|(d.iloc[:,1:]<=0)).any(axis=1).sum())))
    return d.sort_values('date').reset_index(drop=True)

def indicators(d):
    d=clean(d);c=d.close
    for n in (20,60,120):d['ma'+str(n)]=c.rolling(n).mean()
    d['slope']=d.ma60/d.ma60.shift(5)-1;d['ret20']=c/c.shift(20)-1
    tr=pd.concat([d.high-d.low,(d.high-c.shift()).abs(),(d.low-c.shift()).abs()],axis=1).max(axis=1)
    d['atr']=tr.rolling(14).mean()/c;d['volref']=d.atr.rolling(60).median()
    return d.set_index('date')

def regime(d,day,calendar):
    day=pd.Timestamp(str(day)[:10]);prev=calendar[calendar<day]
    if d is None or not len(prev) or prev[-1] not in d.index:return 'unknown'
    r=d.loc[prev[-1]]
    if r.isna().any():return 'unknown'
    trend='up' if r.close>r.ma20>r.ma60 and r.close>r.ma120 and r.slope>0 else 'down' if r.close<r.ma20<r.ma60 and r.close<r.ma120 and r.slope<0 else 'range'
    return trend+('/high' if r.atr>r.volref else '/low')

START='2024-01-01'
END='2026-12-25'
SOURCES=('baostock','sina','eastmoney')

def ak_api(module,new,old):
    try:return getattr(module,new)
    except AttributeError:return getattr(module,old)

def fetch(code,out,source):
    if source=='baostock':
        import baostock as bs
        if bs.login().error_code!='0':raise RuntimeError('login failed')
        try:
            r=bs.query_history_k_data_plus(INDICES[code],'date,open,high,low,close',start_date=START,end_date=END,frequency='d',adjustflag='3')
            rows=[]
            while r.error_code=='0' and r.next():rows.append(r.get_row_data())
            if r.error_code!='0':raise RuntimeError(r.error_msg)
            d=pd.DataFrame(rows,columns=r.fields)
        finally:bs.logout()
    else:
        import akshare as ak
        symbol=INDICES[code].replace('.','')
        if source=='sina':d=ak_api(ak,'index_zh_daily_sina','stock_zh_index_daily')(symbol=symbol)
        elif source=='eastmoney':d=ak_api(ak,'index_zh_daily_em','stock_zh_index_daily_em')(symbol=symbol)
        else:raise ValueError('unknown source')
    validated(d).to_csv(out,index=False)

def validated(d):
    d=clean(d);d=d[(d.date>=START)&(d.date<=END)]
    if len(d)<600 or d.date.min()>pd.Timestamp(START)+pd.Timedelta(days=10) or d.date.max()<pd.Timestamp(END)-pd.Timedelta(days=7):raise ValueError('insufficient historical coverage')
    return d

def load_index(code,cache):
    path=cache/(code+'.csv');tmp=cache/(code+'.tmp')
    errors=[]
    manual=ROOT/'data'/ (code+'.csv')
    if manual.exists():
        try:return indicators(validated(pd.read_csv(manual))),'ok (manual CSV)'
        except Exception as e:errors.append('manual: '+str(e))
    for source in SOURCES:
        try:
            tmp.unlink(missing_ok=True)
            subprocess.run([sys.executable,__file__,'fetch',code,str(tmp),source],timeout=45,check=True,capture_output=True,text=True)
            d=validated(pd.read_csv(tmp));tmp.replace(path)
            return indicators(d),'ok ('+source+')'
        except Exception as e:
            detail=(getattr(e,"stderr",None) or str(e))[-900:];errors.append(source+": "+detail);print(code,source,detail,flush=True)
        finally:tmp.unlink(missing_ok=True)
    try:return indicators(validated(pd.read_csv(path))),'cached after failure'
    except Exception as e:return None,'unavailable: '+'; '.join(errors)+'; cache: '+str(e)

def stats(rows):
    v=[float(x['net']) for x in rows];n=len(v);p=[x for x in v if x>0];l=[x for x in v if x<0]
    means=[st.mean([x['net'] for x in rows if x['period']==k]) for k in PERIODS if any(x['period']==k for x in rows)]
    return dict(n=n,mean=st.mean(v) if n else None,worst=min(means) if len(means)==3 else None,period_std=st.pstdev(means) if len(means)==3 else None,positive_periods=sum(x>0 for x in means),covered_periods=len(means),win=100*len(p)/n if n else None,pf=sum(p)/-sum(l) if l else None,without_best=st.mean(sorted(v)[:-1]) if n>1 else None,mdd=st.mean([x['mdd'] for x in rows if x.get('mdd') is not None]) if any(x.get('mdd') is not None for x in rows) else None,trigger=100*sum(x['reason']!='time_cap' for x in rows)/n if n else None,adequate=n>=30 and all(sum(x['period']==k for x in rows)>=10 for k in PERIODS))

PAIRS=(('A02','C03'),('A02','A03'),('A0','A02'),('C03','C06'))

def joint_analysis(records):
    from collections import defaultdict
    groups=defaultdict(list)
    for r in records:
        groups[(r['period'],r['code'],str(r['confirm'])[:10])].append(r)
    trades=[];excluded=0
    for key,rows in sorted(groups.items()):
        profiles=sorted({r['profile'] for r in rows})
        # Choose the latest confirmation, then fixed profile/signal order, never returns.
        latest=max(str(r['confirm']) for r in rows)
        anchor=min((r['profile'],r['signal']) for r in rows if str(r['confirm'])==latest)
        chosen=[r for r in rows if str(r['confirm'])==latest and (r['profile'],r['signal'])==anchor]
        if len(chosen)!=len(POSITIONS) or len({r['strategy'] for r in chosen})!=len(POSITIONS):
            excluded+=1;continue
        labels=['all_days', 'single' if len(profiles)==1 else 'double' if len(profiles)==2 else 'triple_plus']
        if len(profiles)>=2:labels.append('multi')
        if any(p.startswith('A') for p in profiles) and any(p.startswith('C') for p in profiles):labels.append('A+C')
        labels.extend('+'.join(pair) for pair in PAIRS if set(pair)<=set(profiles))
        trades.extend(dict(r,paths=profiles,groups=labels,day=key[2]) for r in chosen)
    summary=[]
    for label in ('all_days','single','double','triple_plus','multi','A+C',*('+'.join(p) for p in PAIRS)):
        for strategy in POSITIONS.values():
            rows=[r for r in trades if label in r['groups'] and r['strategy']==strategy]
            for index,env in [('all','all')]+[(k,e) for k in INDICES for e in ('up/high','up/low','range/high','range/low','down/high','down/low','unknown')]:
                subset=rows if index=='all' else [r for r in rows if r['env'][index]==env]
                summary.append(dict(group=label,strategy=strategy,index=index,regime=env,**stats(subset)))
    return dict(joint_records=trades,joint_summary=summary,joint_days=len(trades)//len(POSITIONS),excluded_days=excluded)

def compare_daily(records,history,coverage):
    # Coverage must be explicitly attested for each stock/date, including no-signal days.
    if not history.exists() or not coverage.exists():return dict(status='waiting_for_v281_exports',rows=[],counts={})
    def keys(path):
        d=pd.read_csv(path,dtype=str,keep_default_na=False)
        if not {'period','code','day'}<=set(d.columns):raise ValueError('expected period,code,day')
        out=set()
        for r in d.to_dict('records'):
            if r['period'] not in PERIODS or not (len(r['code'])==6 and r['code'].isdigit()):raise ValueError('invalid period/code')
            day=pd.Timestamp(r['day']).strftime('%Y-%m-%d')
            out.add((r['period'],r['code'],day))
        return out
    try:daily=keys(history);covered=keys(coverage)
    except Exception as e:return dict(status='invalid_v281_exports: '+str(e),rows=[],counts={})
    if not daily<=covered:return dict(status='daily signals outside declared coverage',rows=[],counts={})
    research={(r['period'],r['code'],r['day']):r['paths'] for r in records if r['strategy']=='S1'}
    rows=[];counts={}
    for k in sorted(set(research)|daily):
        paths=research.get(k,[]);label='unverified' if k not in covered else 'both' if k in daily and paths else 'daily_without_archived_research' if k in daily else 'research_only'
        counts[label]=counts.get(label,0)+1
        rows.append(dict(period=k[0],code=k[1],day=k[2],daily=(k in daily) if k in covered else None,research=bool(paths),paths='+'.join(paths),classification=label))
    return dict(status='compared_attested_coverage',rows=rows,counts=counts)

def main():
    site=ROOT/'site';data={p:json.loads((site/f'research_v296_{p}.json').read_text()) for p in PERIODS}
    common=set.intersection(*(set(d['common_codes']) for d in data.values()))
    for d in data.values():
        if d['processed']!=d['target'] or d['success']!=d['target']:raise ValueError('V296 incomplete')
    keys=[r['strategy'] for r in data['baseline']['rows'] if r['profile']=='A0' and r['signal']=='all']
    if len(keys)!=20 or len(set(keys))!=20:raise ValueError('unexpected strategy order')
    cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);frames={};status={}
    for code in INDICES:
        frames[code],status[code]=load_index(code,cache)
    cal=frames['000001.SH'];calendar=cal.index if cal is not None else pd.DatetimeIndex([])
    records=[]
    for period,d in data.items():
        for e in d['events']:
            if e['code'] not in common or e['profile'] not in PROFILES or not all(e['exits'].get(k) is not None for k in keys):continue
            env={k:regime(f,e['confirm'],calendar) for k,f in frames.items()}
            for i,label in POSITIONS.items():
                x=e['exits'][keys[i]];records.append(dict(period=period,code=e['code'],profile=e['profile'],signal=e['signal'],confirm=e['confirm'],strategy=label,net=float(x['net']),mdd=x.get('mdd'),reason=x['reason'],env=env))
    result=dict(status=status,common=len(common),records=records,summary=[])
    for profile in PROFILES:
        for strategy in POSITIONS.values():
            r=[x for x in records if x['profile']==profile and x['strategy']==strategy]
            result['summary'].append(dict(profile=profile,strategy=strategy,index='all',regime='all',**stats(r)))
            for code in INDICES:
                for env in ('up/high','up/low','range/high','range/low','down/high','down/low','unknown'):
                    result['summary'].append(dict(profile=profile,strategy=strategy,index=code,regime=env,**stats([x for x in r if x['env'][code]==env])))
    result.update(joint_analysis(records))
    result['integration']=compare_daily(result['joint_records'], ROOT/'data/daily_v281_history.csv', ROOT/'data/daily_v281_coverage.csv')
    pd.DataFrame(result['integration']['rows'],columns=['period','code','day','daily','research','paths','classification']).to_csv(site/'research_v299_compare.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(result['joint_summary']).to_csv(site/'research_v299_joint.csv',index=False,encoding='utf-8-sig')
    (site/'research_v299.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    pd.DataFrame(result['summary']).to_csv(site/'research_v299.csv',index=False,encoding='utf-8-sig')
if __name__=='__main__':
    if len(sys.argv)>1:fetch(sys.argv[2],sys.argv[3],sys.argv[4])
    else:main()
