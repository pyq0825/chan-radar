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


if __name__=='__main__':
    fetch(sys.argv[2],sys.argv[3],sys.argv[4])
