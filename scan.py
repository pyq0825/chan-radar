import json, os, time, socket
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import pandas as pd
import akshare as ak
import baostock as bs
from engine import normalize, scan

socket.setdefaulttimeout(25)
NOW=datetime.now(ZoneInfo('Asia/Shanghai'))
END=NOW.date() if NOW.hour>=15 else NOW.date()-timedelta(days=1)
START=END-timedelta(days=240)
S,E=START.strftime('%Y%m%d'),END.strftime('%Y%m%d')
PROBE=os.getenv('SCAN_MODE','probe')=='probe'
WATCH={'000603':'盛达资源','002239':'奥特佳'}
PREFIX=('600','601','603','605','688','689','000','001','002','003','300','301','920')
rows=[]; reports=[]; logged=False; disabled=set(); failures={}

def read_bs(rs):
    if rs.error_code!='0': raise RuntimeError(rs.error_msg)
    data=[]
    while rs.next(): data.append(rs.get_row_data())
    if rs.error_code!='0': raise RuntimeError(rs.error_msg)
    return pd.DataFrame(data,columns=rs.fields)

def attempt(source,fn):
    if source in disabled: raise RuntimeError(source+' disabled for this run')
    try:
        result=fn(); failures[source]=0; return result
    except Exception as exc:
        failures[source]=failures.get(source,0)+1
        text=str(exc); print('SOURCE_ERROR',source,text[:250],flush=True)
        if failures[source]>=3 or any(x in text.lower() for x in ['限流','429','connection reset','502','403']):
            disabled.add(source); print('SOURCE_PAUSED',source,flush=True)
        raise

def clean(raw):
    d=normalize(raw.rename(columns={'date':'time','开盘价':'open','最高价':'high','最低价':'low','收盘价':'close'}))
    d=d[(d.time.dt.date>=START)&(d.time.dt.date<=END)].reset_index(drop=True)
    if len(d)<45: raise ValueError('fewer than 45 usable bars')
    if (END-d.time.iloc[-1].date()).days>7: raise ValueError('stale last bar: '+str(d.time.iloc[-1]))
    return d

def stock_list():
    for source,fn in [('BaoStock list',lambda:read_bs(bs.query_stock_basic()).query("type == '1' and status == '1'").rename(columns={'code_name':'name'})),('Exchange list',lambda:pd.concat([ak.stock_info_sh_name_code(symbol='主板A股').rename(columns={'证券代码':'code','证券简称':'name'}),ak.stock_info_sh_name_code(symbol='科创板').rename(columns={'证券代码':'code','证券简称':'name'}),ak.stock_info_sz_name_code(symbol='A股列表').rename(columns={'A股代码':'code','A股简称':'name'}),ak.stock_info_bj_name_code().rename(columns={'证券代码':'code','证券简称':'name'})],ignore_index=True))] if logged else [('Exchange list',lambda:ak.stock_info_a_code_name())]:
        try:
            u=attempt(source,fn)[['code','name']].dropna().copy();u.code=u.code.astype(str).str.split('.').str[-1].str.zfill(6);u=u[u.code.str.startswith(PREFIX)&~u.name.str.contains('ST|退市',case=False,regex=True)];u=u.drop_duplicates('code')
            if len(u)<1000:raise ValueError('stock universe unexpectedly small')
            print('UNIVERSE',source,len(u),'BSE',sum(u.code.str.startswith('920')),flush=True);return u
        except Exception as e:print('LIST_FAILED',source,str(e),flush=True)
    raise RuntimeError('no usable full stock universe')

def stock_hist(code):
    market='sh' if code.startswith('6') else 'bj' if code.startswith('920') else 'sz'
    opts=[]
    if logged:opts.append(('BaoStock',lambda:clean(read_bs(bs.query_history_k_data_plus(market+'.'+code,'date,open,high,low,close,volume',start_date=str(START),end_date=str(END),frequency='d',adjustflag='2')))))
    opts.append(('Tencent',lambda:clean(ak.stock_zh_a_hist_tx(symbol=market+code,start_date=S,end_date=E,adjust='qfq'))))
    for source,fn in opts:
        try:return attempt(source,fn),source
        except Exception:pass
    raise RuntimeError('all stock history sources unavailable')

def record(kind,code,name,d,source,report):
    result=scan(d);report['valid']+=1;report['sources'][source]=report['sources'].get(source,0)+1
    report['latest']=max(report.get('latest',''),str(d.time.iloc[-1].date()))
    for x in result:rows.append(dict(code=code,name=name,kind=kind,source=source,**x))
    if PROBE or code in WATCH or report['valid']%100==0:print('DATA_OK',code,name,source,'bars',len(d),'last',str(d.time.iloc[-1]),'signals',len(result),flush=True)

def report_for(kind):
    r=dict(kind=kind,total=0,valid=0,errors=0,status='ok',sources={});reports.append(r);return r

def board(kind):
    r=report_for(kind)
    for provider in ['THS','EM']:
        try:
            fn=getattr(ak,'stock_board_'+kind+'_name_'+provider.lower())
            u=attempt(provider+' list',fn).rename(columns={'板块名称':'name','板块代码':'code'})[['code','name']].dropna().drop_duplicates('name')
            if u.empty:raise ValueError('empty board list')
            break
        except Exception as e:print('BOARD_LIST_FAILED',kind,provider,str(e),flush=True)
    else:r['status']='board lists unavailable';return
    if PROBE:u=u.head(1)
    r['total']=len(u);r['status']=provider; consecutive=0
    for _,item in u.iterrows():
        try:
            name=str(item['name']);code=str(item.code)
            if provider=='THS':fn=lambda:clean(getattr(ak,'stock_board_'+kind+'_index_ths')(symbol=name,start_date=S,end_date=E))
            else:fn=lambda:clean(getattr(ak,'stock_board_'+kind+'_hist_em')(symbol=name,start_date=S,end_date=E,period='日k',adjust=''))
            d=attempt(provider+' history',fn);record(kind,code,name,d,provider,r);consecutive=0
        except Exception as e:
            r['errors']+=1;consecutive+=1;print('BOARD_FAILED',kind,str(e),flush=True)
            if consecutive>=3:r['status']+='; stopped after failures';break
        time.sleep(1)

def main():
    global logged
    try:
        login=bs.login();logged=login.error_code=='0';print('BAOSTOCK_LOGIN',login.error_code,login.error_msg,flush=True)
    except Exception as e:print('BAOSTOCK_LOGIN_FAILED',str(e),flush=True)
    r=report_for('stock')
    try:
        u=pd.DataFrame({'code':list(WATCH),'name':list(WATCH.values())}) if PROBE else stock_list();r['total']=len(u); consecutive=0
        for _,item in u.iterrows():
            code=str(item.code);name=str(item['name'])
            try:d,source=stock_hist(code);record('stock',code,name,d,source,r);consecutive=0
            except Exception as e:
                r['errors']+=1;consecutive+=1;print('STOCK_FAILED',code,str(e),flush=True)
                if consecutive>=10:r['status']='stopped after repeated failures';break
            time.sleep(.6)
    except Exception as e:r['status']=str(e);print('STOCK_LIST_FAILED',str(e),flush=True)
    finally:
        if logged:
            try:bs.logout()
            except Exception:pass
    for kind in ['industry','concept']:board(kind)
    print('SCAN_SUMMARY',json.dumps(reports,ensure_ascii=False),flush=True)
    if PROBE:
        if r['valid']!=2:raise SystemExit('PROBE_FAILED: both watch stocks must have valid bars')
        print('PROBE_OK: stock data verified; see board reports separately',flush=True);return
    if not r['total'] or r['valid']/r['total']<.8:raise SystemExit('PUBLISH_BLOCKED: stock coverage below 80%; previous website retained')
    for report in reports:
        report['status']+='; '+str(report['total']-report['valid'])+' not covered; sources '+str(report['sources'])+'; latest '+report.get('latest','unknown')
    Path('site').mkdir(exist_ok=True)
    Path('site/data.json').write_text(json.dumps(dict(updated=NOW.isoformat(),reports=reports,rows=rows),ensure_ascii=False,allow_nan=False),encoding='utf-8')
if __name__=='__main__':main()
