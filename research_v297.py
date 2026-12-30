import csv,json,sys,subprocess,statistics as st, math
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
PERIODS=('baseline','middle','early')
PROFILES=('A0','A02','A03','A04','C03','C06')
INDICES={'000001.SH':'sh.000001','000300.SH':'sh.000300','399006.SZ':'sz.399006','880003':'880003'}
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

def fetch(code,out):
    if code=='880003':
        p=ROOT/'data/tdx_880003.csv'
        if p.exists():
            try:d=pd.read_csv(p,encoding='utf-8-sig')
            except UnicodeDecodeError:d=pd.read_csv(p,encoding='gb18030')
        else:
            from pytdx.hq import TdxHq_API
            from pytdx.config.hosts import hq_hosts
            d=None
            for _,ip,port in hq_hosts[:4]:
                api=TdxHq_API()
                try:
                    if not api.connect(ip,port,time_out=5):continue
                    for market in (1,0):
                        found=False
                        for offset in range(0,api.get_security_count(market),1000):
                            if any(str(x.get('code'))=='880003' and '\u5e73\u5747\u80a1\u4ef7' in str(x.get('name')) for x in (api.get_security_list(market,offset) or [])):found=True;break
                        if found:
                            bars=sum([(api.get_index_bars(9,market,'880003',i,800) or []) for i in (0,800)],[])
                            if bars:d=pd.DataFrame(bars);break
                    if d is not None:break
                finally:api.disconnect()
            if d is None:raise ValueError('880003 identity or data unavailable; upload CSV')
    else:
        import baostock as bs
        if bs.login().error_code!='0':raise RuntimeError('login failed')
        try:
            r=bs.query_history_k_data_plus(INDICES[code],'date,open,high,low,close',start_date='2024-01-01',end_date='2026-12-25',frequency='d',adjustflag='3')
            rows=[]
            while r.error_code=='0' and r.next():rows.append(r.get_row_data())
            if r.error_code!='0':raise RuntimeError(r.error_msg)
            d=pd.DataFrame(rows,columns=r.fields)
        finally:bs.logout()
    clean(d).to_csv(out,index=False)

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
        path=cache/(code+'.csv');tmp=cache/(code+'.tmp')
        try:
            subprocess.run([sys.executable,__file__,'fetch',code,str(tmp)],timeout=150,check=True);tmp.replace(path)
            status[code]='ok (CSV)' if code=='880003' and (ROOT/'data/tdx_880003.csv').exists() else 'ok (API)'
        except Exception as e:status[code]='cached after failure' if path.exists() else 'unavailable: '+str(e)
        frames[code]=indicators(pd.read_csv(path)) if path.exists() else None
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
    (site/'research_v297.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    pd.DataFrame(result['summary']).to_csv(site/'research_v297.csv',index=False,encoding='utf-8-sig')
if __name__=='__main__':
    if len(sys.argv)>1:fetch(sys.argv[2],sys.argv[3])
    else:main()
