"""Read-only historical index data recovery; no production scanner access."""
import json,subprocess,sys
from pathlib import Path
from research_v500 import ASOF,END,INDICES,write
from interface_v410 import read_bars,aggregate
ROOT=Path(__file__).resolve().parent

def normalize(df):
    aliases={'time':('time','day','datetime','\u65f6\u95f4'),'open':('open','\u5f00\u76d8'),'high':('high','\u6700\u9ad8'),'low':('low','\u6700\u4f4e'),'close':('close','\u6536\u76d8')}
    cols={k:next((x for x in names if x in df.columns),None) for k,names in aliases.items()}
    if None in cols.values():raise ValueError('Unexpected columns: '+str(list(df.columns)))
    return sorted([{k:str(r[v])[:16] if k=='time' else float(r[v]) for k,v in cols.items()} for _,r in df.iterrows() if '2024-01-01'<=str(r[cols['time']])[:10]<=END],key=lambda r:r['time'])

def fetch(code,path,provider):
    import akshare as ak
    num,exchange=code.split('.');symbol=exchange.lower()+num
    if provider=='sina':
        fn=getattr(ak,'stock_zh_a_minute',None) or getattr(ak,'stock_zh_minute_sina');df=fn(symbol=symbol,period='15',adjust='')
    elif provider=='eastmoney':
        fn=getattr(ak,'index_zh_hist_min_em',None) or getattr(ak,'index_zh_a_hist_min_em');df=fn(symbol=num,period='15',start_date='2024-01-01 09:30:00',end_date=END+' 15:00:00')
    elif provider=='tencent_daily':
        import v330_market as market
        fn=getattr(ak,'index_zh_daily_tx',None) or getattr(ak,'stock_zh_index_daily_tx');df=fn(symbol=symbol,start_date='20240101',end_date=END.replace('-',''));market.validated(df).to_csv(path,index=False);return
    else:raise ValueError('unknown provider')
    rows=normalize(df)
    if not aggregate(rows,15)[0]:raise ValueError('no complete days in requested historical range')
    write(path,rows)

def check_minutes(rows,daily):
    complete,_=aggregate(rows,15);groups={};ref={b['day']:b for b in daily};valid=[];rejected=[]
    for row in complete:groups.setdefault(row['time'][:10],[]).append(row)
    for day,rs in groups.items():
        b=ref.get(day);o=rs[0]['open'];c=rs[-1]['close'];h=max(r['high'] for r in rs);l=min(r['low'] for r in rs)
        if b and all(abs(x/b[k]-1)<=.005 for k,x in [('open',o),('close',c),('high',h),('low',l)]):valid.extend(rs)
        else:rejected.append(day)
    return valid,rejected

def daily_load(code):
    import pandas as pd
    import v330_market as market
    cache=ROOT/'.cache_v500_fix1';cache.mkdir(exist_ok=True);errors=[];p=cache/f'{code}.csv'
    for f in (ROOT/'data'/f'{code}.csv',p,ROOT/'.cache_v297'/f'{code}.csv'):
        if f.exists():
            try:return market.indicators(market.validated(pd.read_csv(f))),str(f.relative_to(ROOT)),errors
            except Exception as e:errors.append(str(e))
    prior=ROOT/'site/research_v500.json'
    if prior.exists():
        try:
            a=json.loads(prior.read_text(encoding='utf8'));bars=a['indices'][code]['chart']['bars'];d=market.validated(pd.DataFrame(bars).rename(columns={'day':'date'}));return market.indicators(d),'V5.0 archived OHLC',errors
        except Exception as e:errors.append('archive: '+str(e))
    tmp=cache/f'{code}.incoming.csv'
    for source in ('tencent_daily','baostock','sina','eastmoney'):
        try:
            tmp.unlink(missing_ok=True);cmd=[sys.executable,__file__,'fetch',code,str(tmp),source] if source=='tencent_daily' else [sys.executable,market.__file__,'fetch',code,str(tmp),source];subprocess.run(cmd,timeout=45,check=True,capture_output=True,text=True);d=market.validated(pd.read_csv(tmp));tmp.replace(p);return market.indicators(d),source,errors
        except Exception as e:errors.append(source+': '+(getattr(e,'stderr',None) or str(e))[-650:])
        finally:tmp.unlink(missing_ok=True)
    return None,'missing',errors

def minute_load(code,daily):
    cache=ROOT/'data/v500_fix1_cache';cache.mkdir(parents=True,exist_ok=True);errors=[];p=cache/f'{code}.csv'
    if not daily:return [],'missing_daily_reference',errors
    paths=[ROOT/'data/v410_intraday'/f'{code}.csv',p]+[ROOT/f'data/{v}_cache'/f'{code}.csv' for v in ('v500','v430','v420')]
    for f in paths:
        if f.exists():
            try:
                rows,rejected=check_minutes(read_bars(f,ASOF),daily)
                if rows:return rows,str(f.relative_to(ROOT)),errors+['rejected days: '+str(len(rejected))]
                errors.append(str(f.name)+': no verified complete days')
            except Exception as e:errors.append(str(e))
    tmp=cache/f'{code}.incoming.csv'
    for source in ('sina','eastmoney'):
        try:
            tmp.unlink(missing_ok=True);subprocess.run([sys.executable,__file__,'fetch',code,str(tmp),source],timeout=45,check=True,capture_output=True,text=True);rows,rejected=check_minutes(read_bars(tmp,ASOF),daily)
            if not rows:raise ValueError('no complete days match daily OHLC')
            write(p,rows);return rows,source,errors+['rejected days: '+str(len(rejected))]
        except Exception as e:errors.append(source+': '+(getattr(e,'stderr',None) or str(e))[-900:])
        finally:tmp.unlink(missing_ok=True)
    return [],'missing',errors
if __name__=='__main__':
    if sys.argv[2] not in INDICES:raise ValueError('index only')
    fetch(sys.argv[2],Path(sys.argv[3]),sys.argv[4])
