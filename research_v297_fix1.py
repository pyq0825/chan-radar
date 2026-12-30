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
    if d.empty or d.date.duplicated().any() or not d.iloc[:,1:].applymap(math.isfinite).all().all() or (d.iloc[:,1:]<=0).any().any() or (d.high<d[['open','close','low']].max(axis=1)).any() or (d.low>d[['open','close','high']].min(axis=1)).any():raise ValueError('invalid index OHLC')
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
        if source=='sina':d=ak.stock_zh_index_daily(symbol=symbol)
        elif source=='eastmoney':d=ak.stock_zh_index_daily_em(symbol=symbol)
        else:raise ValueError('unknown source')
    validated(d).to_csv(out,index=False)

def validated(d):
    d=clean(d);d=d[(d.date>=START)&(d.date<=END)]
    if len(d)<600 or d.date.min()>pd.Timestamp(START)+pd.Timedelta(days=10) or d.date.max()<pd.Timestamp(END)-pd.Timedelta(days=7):raise ValueError('insufficient historical coverage')
    return d

def load_index(code,cache):
    path=cache/(code+'.csv');tmp=cache/(code+'.tmp')
    for source in SOURCES:
        try:
            tmp.unlink(missing_ok=True)
            subprocess.run([sys.executable,__file__,'fetch',code,str(tmp),source],timeout=45,check=True)
            d=validated(pd.read_csv(tmp));tmp.replace(path)
            return indicators(d),'ok ('+source+')'
        except Exception as e:
            print(code,source,str(e),flush=True)
        finally:tmp.unlink(missing_ok=True)
    try:return indicators(validated(pd.read_csv(path))),'cached after failure'
    except Exception as e:return None,'unavailable: '+str(e)

def stats(rows):
    v=[float(x['net']) for x in rows];n=len(v);p=[x for x in v if x>0];l=[x for x in v if x<0]
    means=[st.mean([x['net'] for x in rows if x['period']==k]) for k in PERIODS if any(x['period']==k for x in rows)]
    return dict(n=n,mean=st.mean(v) if n else None,worst=min(means) if len(means)==3 else None,period_std=st.pstdev(means) if len(means)==3 else None,positive_periods=sum(x>0 for x in means),covered_periods=len(means),win=100*len(p)/n if n else None,pf=sum(p)/-sum(l) if l else None,without_best=st.mean(sorted(v)[:-1]) if n>1 else None,mdd=st.mean([x['mdd'] for x in rows if x.get('mdd') is not None]) if any(x.get('mdd') is not None for x in rows) else None,trigger=100*sum(x['reason']!='time_cap' for x in rows)/n if n else None,adequate=n>=30 and all(sum(x['period']==k for x in rows)>=10 for k in PERIODS))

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
    (site/'research_v297_fix1.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    pd.DataFrame(result['summary']).to_csv(site/'research_v297_fix1.csv',index=False,encoding='utf-8-sig')
if __name__=='__main__':
    if len(sys.argv)>1:fetch(sys.argv[2],sys.argv[3],sys.argv[4])
    else:main()
