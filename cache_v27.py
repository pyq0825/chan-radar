"""Validated incremental cache for existing BaoStock fetch(code,freq,start,end)."""
import hashlib,json,os,time
from io import StringIO
from pathlib import Path
import pandas as pd
import numpy as np

class Cache:
    def __init__(self,fetch,root='.cache_v27',mode='auto',audit=5):
        self.fetch=fetch;self.root=Path(root);self.root.mkdir(exist_ok=True,parents=True);self.mode=mode;self.audit=audit;self.stats=dict(requests=0,full=0,incremental=0,rebuild=0,retries=0,download_rows=0,download_seconds=0.,audit_pass=0,audit_fail=0);self.errors=[];self.audits=[]
    def network(self,code,freq,start,end):
        for attempt in range(2):
            t=time.monotonic();self.stats['requests']+=1
            try:
                d=self.fetch(code,freq,str(start),str(end));self.stats['download_rows']+=len(d);return self.validate(d,freq)
            except Exception as e:
                self.errors.append(dict(code=code,freq=freq,start=str(start),end=str(end),attempt=attempt+1,error=str(e)))
                if attempt:raise
                self.stats['retries']+=1;time.sleep(.5)
            finally:self.stats['download_seconds']+=time.monotonic()-t
    @staticmethod
    def validate(d,freq):
        d=d.copy().reset_index(drop=True);k='date' if freq=='d' else 'time';cols=['open','high','low','close','volume'];a=d[cols].apply(pd.to_numeric,errors='coerce');bad=(~np.isfinite(a)).any(axis=1)|(a[['open','high','low','close']]<=0).any(axis=1)|(a.volume<0)|(a.high<a[['open','close','low']].max(axis=1))|(a.low>a[['open','close','high']].min(axis=1))|d[k].duplicated(keep=False)|d[k].isna()
        if d.empty:raise ValueError('empty data')
        if bad.any():raise ValueError('invalid OHLCV: '+d.loc[bad,[k]+cols].head(5).to_json(orient='records',date_format='iso'))
        return d.sort_values(k).reset_index(drop=True)
    def __call__(self,code,freq,start,end):
        if freq not in ('d','30'):return self.fetch(code,freq,start,end)
        start,end=str(start)[:10],str(end)[:10];key='date' if freq=='d' else 'time';p=self.root/(hashlib.sha256(('baostock-adjust2-v1|'+code+'|'+freq).encode()).hexdigest()+'.json');cached=None;meta={}
        if self.mode!='full' and p.exists():
            try:
                obj=json.loads(p.read_text());meta=obj['meta'];raw=obj['frame'];assert hashlib.sha256(raw.encode()).hexdigest()==obj['sha256'];cached=pd.read_json(StringIO(raw),orient='table',precise_float=True);cached=self.validate(cached,freq)
                if meta['start']>start or meta['end']>end or (pd.Timestamp(end)-pd.Timestamp(meta['full_date'])).days>=30:cached=None
            except Exception:cached=None
        def subset(d):return d[(d.date>=pd.Timestamp(start))&(d.date<=pd.Timestamp(end))].reset_index(drop=True)
        def full():
            self.stats['full']+=1;return self.network(code,freq,start,end)
        if cached is None:d=full();full_date=end
        else:
            overlap=max(start,(pd.Timestamp(meta['end'])-pd.Timedelta(days=14)).strftime('%Y-%m-%d'));full_date=meta['full_date']
            try:
                new=self.network(code,freq,overlap,end);a=cached[(cached.date>=pd.Timestamp(overlap))&(cached.date<=pd.Timestamp(meta['end']))].reset_index(drop=True);b=new[new.date<=pd.Timestamp(meta['end'])].reset_index(drop=True)
                if len(a)<(2 if freq=='d' else 16) or not self.equal(a,b):raise ValueError('overlap mismatch or insufficient overlap')
                d=subset(pd.concat([cached[cached.date<pd.Timestamp(overlap)],new],ignore_index=True));d=self.validate(d,freq);self.stats['incremental']+=1
                if self.stats['incremental']<=self.audit:
                    actual=full();ok=self.equal(d,actual);self.stats['audit_pass' if ok else 'audit_fail']+=1;self.audits.append(dict(code=code,freq=freq,equal=ok));d=actual;full_date=end
                    if not ok:self.stats['rebuild']+=1
            except Exception:
                self.stats['rebuild']+=1;d=full();full_date=end
        d=subset(d);d=self.validate(d,freq)
        raw=d.to_json(orient='table',date_format='iso',date_unit='ns',double_precision=15,index=False);obj=dict(meta=dict(start=start,end=end,full_date=full_date),frame=raw,sha256=hashlib.sha256(raw.encode()).hexdigest());tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj),encoding='utf-8');os.replace(tmp,p);return d
    @staticmethod
    def equal(a,b):
        try:pd.testing.assert_frame_equal(a.reset_index(drop=True),b.reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-12);return True
        except AssertionError:return False
