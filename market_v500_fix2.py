"""Historical data infrastructure; no stock scan. Network providers are probes."""
import os,sys,subprocess,struct,math
from datetime import datetime
from pathlib import Path
from market_v500_fix1 import ROOT,ASOF,END,INDICES,check_minutes,daily_load,normalize
from research_v420 import write
from interface_v410 import read_bars,SLOTS

def convert_lc5(path):
    raw=Path(path).read_bytes();fmt=struct.Struct('<HHfffffII')
    if len(raw)%fmt.size:raise ValueError('invalid lc5 length')
    groups={};seen=set()
    for d,m,o,h,l,c,amount,vol,res in fmt.iter_unpack(raw):
        year=2004+d//2048;md=d%2048;t=datetime(year,md//100,md%100,m//60,m%60)
        if t>ASOF or t.year<2024:continue
        if t.weekday()>4 or not all(math.isfinite(x) and x>0 for x in (o,h,l,c)) or h<max(o,l,c) or l>min(o,h,c):raise ValueError('invalid lc5 bar')
        minute=t.hour*60+t.minute;base=570 if 570<minute<=690 else 780 if 780<minute<=900 else -1
        if base<0 or (minute-base)%5:raise ValueError('invalid 5m session end')
        if t in seen:raise ValueError('duplicate 5m bar')
        seen.add(t);end=base+((minute-base+14)//15)*15;key=t.strftime('%Y-%m-%d')+' %02d:%02d'%(end//60,end%60);groups.setdefault(key,[]).append((t,o,h,l,c))
    rows=[]
    for key,rs in sorted(groups.items()):
        if len(rs)!=3:continue
        rs.sort();rows.append(dict(time=key,open=rs[0][1],high=max(r[2] for r in rs),low=min(r[3] for r in rs),close=rs[-1][4]))
    return rows

def probe(code,path,provider):
    if provider=='baostock':
        import baostock as bs
        login=bs.login()
        if login.error_code!='0':raise RuntimeError(login.error_msg)
        try:
            num,ex=code.split('.');r=bs.query_history_k_data_plus(ex.lower()+'.'+num,'date,time,open,high,low,close',start_date='2024-01-01',end_date=END,frequency='15',adjustflag='3');rows=[]
            while r.error_code=='0' and r.next():
                day,t,o,h,l,c=r.get_row_data();stamp=datetime.strptime(t[:14],'%Y%m%d%H%M%S');rows.append(dict(time=stamp.strftime('%Y-%m-%d %H:%M'),open=float(o),high=float(h),low=float(l),close=float(c)))
            if r.error_code!='0':raise RuntimeError(r.error_msg)
        finally:bs.logout()
    elif provider=='sina':
        import akshare as ak
        import inspect
        names=[n for n in dir(ak) if 'minute' in n.lower() and 'sina' in n.lower() and ('stock' in n.lower() or 'index' in n.lower())]
        # Only known compatible names; do not guess signature or call unrelated instruments.
        fn=None
        for name in ('stock_zh_a_minute','stock_zh_minute_sina','stock_zh_a_minute_sina'):
            try:
                candidate=getattr(ak,name);params=inspect.signature(candidate).parameters
                if 'symbol' in params and 'period' in params:fn=candidate;break
            except (AttributeError,ValueError,TypeError):pass
        if fn is None:raise RuntimeError('AKShare '+str(getattr(ak,'__version__','unknown'))+' no supported Sina interface; discovered '+str(names))
        num,ex=code.split('.');kwargs=dict(symbol=ex.lower()+num,period='15')
        if 'adjust' in inspect.signature(fn).parameters:kwargs['adjust']=''
        rows=normalize(fn(**kwargs))
    elif provider=='eastmoney':
        from market_v500_fix1 import fetch
        return fetch(code,path,provider)
    else:raise ValueError('unsupported provider')
    if not rows:raise ValueError('empty response; provider may not support index minutes')
    write(path,rows)

def minute_load(code,daily):
    cache=ROOT/'data/v500_fix2_cache';cache.mkdir(parents=True,exist_ok=True);p=cache/f'{code}.csv';errors=[]
    if not daily:return [],'missing_daily_reference',errors
    paths=[ROOT/'data/v410_intraday'/f'{code}.csv',p]+[ROOT/f'data/{v}_cache'/f'{code}.csv' for v in ('v500_fix1','v500','v430','v420')]
    for f in paths:
        if f.exists():
            try:
                rows,rejected=check_minutes(read_bars(f,ASOF),daily)
                if rows:write(p,rows);return rows,str(f.relative_to(ROOT)),errors+['rejected days: '+str(len(rejected))]
                errors.append(str(f)+': no verified complete days')
            except Exception as e:errors.append(str(e))
    td=ROOT/'data/tdx_lc5'/f'{code}.lc5'
    if td.exists():
        try:
            rows,rejected=check_minutes(convert_lc5(td),daily)
            if rows:write(p,rows);return rows,'tdx_lc5',errors
            errors.append('tdx: no verified complete days')
        except Exception as e:errors.append('tdx: '+str(e))
    providers=['baostock','sina'];circuit=cache/'eastmoney.blocked'
    if os.getenv('ENABLE_EASTMONEY')=='1' and not circuit.exists():providers.append('eastmoney')
    else:errors.append('eastmoney disabled or circuit open; use local data or explicitly enable after cooldown')
    tmp=cache/f'{code}.incoming.csv'
    for provider in providers:
        if provider=='eastmoney' and circuit.exists():continue
        try:
            tmp.unlink(missing_ok=True);subprocess.run([sys.executable,__file__,'probe',code,str(tmp),provider],timeout=60,check=True,capture_output=True,text=True);rows,rejected=check_minutes(read_bars(tmp,ASOF),daily)
            if not rows:raise ValueError('no complete days match daily OHLC')
            write(p,rows);return rows,provider,errors+['rejected days: '+str(len(rejected))]
        except Exception as e:
            detail=str(getattr(e,'stderr',None) or e);errors.append(provider+': '+detail[-1500:])
            if provider=='eastmoney' and ('RateLimit' in detail or '429' in detail):circuit.write_text('rate limit; explicit reset required')
        finally:tmp.unlink(missing_ok=True)
    return [],'missing',errors
if __name__=='__main__':
    if sys.argv[1]=='convert':
        rows=convert_lc5(sys.argv[2]);
        if not rows:raise ValueError('no complete 15m bars')
        write(Path(sys.argv[3]),rows)
    elif sys.argv[1]=='probe' and sys.argv[2] in INDICES:probe(sys.argv[2],Path(sys.argv[3]),sys.argv[4])
