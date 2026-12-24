import os,json,time,datetime as dt, hashlib, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import akshare as ak
import baostock as bs
from engine import normalize,scan
from zoneinfo import ZoneInfo
TODAY=dt.datetime.now(ZoneInfo('Asia/Shanghai')).date(); END=TODAY.strftime('%Y%m%d'); START=(TODAY-dt.timedelta(days=430)).strftime('%Y%m%d')
TOP=int(os.getenv('TOP_N','500')); MODE=os.getenv('MODE','full'); CACHE=Path('history_cache'); CACHE.mkdir(exist_ok=True)
assert TOP in (100,200,500,1000,2000)
def call(fn,*a,**kw):
    time.sleep(.35); return fn(*a,**kw)
def cached(key,fetch):
    p=CACHE/(hashlib.sha256(key.encode()).hexdigest()+'.csv'); old=pd.read_csv(p) if p.exists() else None
    start=START if old is None else max(START,(pd.Timestamp(old.iloc[-1]['date'])-pd.Timedelta(days=12)).strftime('%Y%m%d'))
    def clean(d):
        d=d.rename(columns={'日期':'date','开盘':'open','最高':'high','最低':'low','收盘':'close','成交量':'volume','开盘价':'open','最高价':'high','最低价':'low','收盘价':'close','成交量(手)':'volume'})
        d=d[['date','open','high','low','close','volume']].copy(); d['date']=pd.to_datetime(d.date).dt.strftime('%Y-%m-%d');
        for c in d.columns[1:]: d[c]=pd.to_numeric(d[c],errors='coerce')
        return d.dropna().sort_values('date').drop_duplicates('date',keep='last')
    new=clean(fetch(start));
    if new.empty: raise ValueError('empty history')
    if old is not None:
        overlap=old.merge(new,on='date'); changed=overlap.empty or ((overlap.close_x-overlap.close_y).abs()>0.011).any()
        if changed: new=clean(fetch(START))
        else: new=clean(pd.concat([old,new]))
    new=new[new.date>=pd.Timestamp(START).strftime('%Y-%m-%d')]
    if len(new)<30 or (TODAY-pd.Timestamp(new.date.iloc[-1]).date()).days>10: raise ValueError('short/stale history')
    new.to_csv(p,index=False); return new,old is not None

def pool():
    for name,fn in [('Sina',ak.stock_zh_a_spot),('EM',ak.stock_zh_a_spot_em)]:
        try:
            d=call(fn); d=d.rename(columns={'代码':'code','名称':'name','成交额':'amount'}); d.code=d.code.astype(str).str.extract(r'(\d{6})')[0]; d.amount=pd.to_numeric(d.amount,errors='coerce'); d=d[d.code.str.match(r'^(600|601|603|605|000|001|002|003|300|301)',na=False)&~d.name.str.contains('ST|退',case=False,na=False)&(d.amount>0)].drop_duplicates('code').sort_values('amount',ascending=False); 
            if len(d)<2000: raise ValueError('incomplete quote pool')
            print('HEAT_SOURCE',name,len(d),flush=True); return d.head(TOP).to_dict('records')
        except Exception as e: print('POOL_ERROR',name,str(e),flush=True)
    raise RuntimeError('no reliable turnover ranking')
def analyze(d,meta):
    return [dict(x,**meta) for x in scan(normalize(d.rename(columns={'date':'time'})),tolerance=.03,window=12)]
def stocks():
    items=pool() if MODE=='full' else [{'code':'000603','name':'盛达资源','amount':0},{'code':'002239','name':'奥特佳','amount':0}]; rows=[]; valid=hits=0; failures=0
    login=bs.login(); use_bs=login.error_code=='0'
    try:
        for i,m in enumerate(items,1):
            code=m['code']; symbol=('sh' if code.startswith('6') else 'sz')+code
            def bao(start):
                r=bs.query_history_k_data_plus(symbol[:2]+'.'+code,'date,open,high,low,close,volume',start_date=pd.Timestamp(start).strftime('%Y-%m-%d'),end_date=str(TODAY),frequency='d',adjustflag='2'); data=[]
                while r.error_code=='0' and r.next(): data.append(r.get_row_data())
                return pd.DataFrame(data,columns=r.fields)
            try:
                try:
                    if not use_bs: raise ValueError('BaoStock unavailable')
                    d,h=cached('bao'+code,bao)
                except Exception: d,h=cached('qq'+code,lambda s:call(ak.stock_zh_a_hist_tx,symbol=symbol,start_date=s,end_date=END,adjust='qfq').rename(columns={'amount':'volume'}))
                rows+=analyze(d,dict(code=code,name=m['name'],kind='stock',rank=i,amount=float(m['amount']))); valid+=1; hits+=int(h); failures=0
            except Exception as e: failures+=1; print('STOCK_ERROR',code,str(e),flush=True)
            print(f'PROGRESS stock {i}/{len(items)} valid={valid} cache={hits}',flush=True)
            if failures>=12: break
    finally:
        if use_bs: bs.logout()
    return rows,dict(kind='stock',total=len(items),valid=valid,cache=hits)
def boards():
    rows=[]; reports=[]; memberships={}
    for kind in ('industry','concept'):
        valid=hits=0; items=[]; source='EM'
        try: items=call(getattr(ak,f'stock_board_{kind}_name_em')).to_dict('records')
        except Exception:
            source='THS'
            try: items=call(getattr(ak,f'stock_board_{kind}_name_ths')).to_dict('records')
            except Exception as e: print('BOARD_LIST_ERROR',kind,e,flush=True)
        if MODE=='probe': items=items[:1]
        bad=0
        for i,m in enumerate(items,1):
            name=m.get('板块名称',m.get('name')); code=str(m.get('板块代码',m.get('code',name)))
            try:
                if source=='EM': fetch=lambda s:call(getattr(ak,f'stock_board_{kind}_hist_em'),symbol=name,start_date=s,end_date=END,adjust='')
                else: fetch=lambda s:call(getattr(ak,f'stock_board_{kind}_index_ths'),symbol=name,start_date=s,end_date=END)
                d,h=cached(source+kind+code,fetch); sig=analyze(d,dict(code=code,name=name,kind=kind)); rows+=sig; valid+=1; hits+=int(h); bad=0
                if sig and source=='EM':
                    try:
                        cons=call(getattr(ak,f'stock_board_{kind}_cons_em'),symbol=name); memberships[name]=set(cons['代码'].astype(str).str.zfill(6))
                    except Exception as e: print('MEMBERSHIP_ERROR',name,e,flush=True)
            except Exception as e: bad+=1; print('BOARD_ERROR',name,e,flush=True)
            print(f'PROGRESS {kind} {i}/{len(items)} valid={valid} cache={hits}',flush=True)
            if bad>=12: break
        reports.append(dict(kind=kind,total=len(items),valid=valid,cache=hits,source=source))
    return rows,reports,memberships
if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=2) as ex:
        a=ex.submit(stocks); b=ex.submit(boards); sr,report=a.result(); br,reports,members=b.result()
    for r in sr: r['resonance']=[n for n,c in members.items() if r['code'] in c]; r['membership_checked']=len(members)
    reports=[report]+reports; print('SCAN_SUMMARY',reports,flush=True)
    if MODE=='probe': raise SystemExit(0 if report['valid']==2 else 1)
    if any(not r['total'] or r['valid']/r['total']<.8 for r in reports): raise RuntimeError('PUBLISH_BLOCKED: coverage below 80%')
    Path('site/data.json').write_text(json.dumps(dict(rows=sr+br,reports=reports,updated=dt.datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),top=TOP),ensure_ascii=False,default=str),encoding='utf8')
