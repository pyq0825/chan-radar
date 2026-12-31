import json,os,sys,time,math,subprocess,datetime as dt
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from .chan_core import Bar,analyze,momentum_series
CFG=json.loads(Path('v600/config.json').read_text());
if os.getenv('V600_STAR') in ('true','false'):CFG['star']=os.environ['V600_STAR']=='true'
if os.getenv('V600_BEIJING') in ('true','false'):CFG['beijing']=os.environ['V600_BEIJING']=='true'
OUT=Path('site/v600'); CACHE=Path('data/v600_cache'); CACHE.mkdir(parents=True,exist_ok=True)
def atomic(p,x):
 p.parent.mkdir(parents=True,exist_ok=True); q=p.with_suffix('.tmp');q.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False));q.replace(p)
def eligible(code,name,star=False,beijing=False):
 return 'ST' not in name.upper() and '退' not in name and (code.startswith(('sh.60','sz.00','sz.30')) or star and code.startswith('sh.688') or beijing and code.startswith('bj.'))
def structure(rows):
 return analyze([Bar(r['day'],r['high'],r['low']) for r in rows],levels=1,closes=[(r['day'],r['close']) for r in rows])['levels'][0]
def candidates(rows,cfg=CFG):
 if len(rows)<120:return []
 a=structure(rows);days=[r['day'] for r in rows];last=rows[-1]['close']; out=[]
 weeks={}
 for r in rows:weeks[dt.date.fromisoformat(r['day'][:10]).isocalendar()[:2]]=r['close']
 w=list(weeks.values());trend=len(w)>=20 and w[-1]>sum(w[-20:])/20
 for s in a['trade_points']:
  if s['kind'] not in ('B2_candidate','B3_candidate') or s['confirmed'] not in days[-cfg['recent']:]:continue
  if s['kind']=='B2_candidate':
   parents=[p for p in a['trade_points'] if p['kind']=='B1_candidate' and p['confirmed']==s.get('parent_confirmed') and p['zone_id']==s['zone_id']]; floor=max([p['price'] for p in parents],default=0)
  else:
   z=[z for z in a['movement_events'] if z['zone_id']==s['zone_id'] and z['event']=='closed_up' and z['confirmed']==s['confirmed']];floor=z[0]['high'] if z else 0
  if floor<=0 or any(r['low']<=floor for r in rows if r['day']>=s['time']) or last>s['price']*1.12:continue
  risk=(last-floor)/last;score=35+20+(15 if trend else 0)+(10 if s['kind']=='B2_candidate' else 0)+(10 if risk<=.08 else 5 if risk<=.15 else 0)
  if score>=cfg['min_score']:out.append(dict(kind=s['kind'][:2],confirmed=s['confirmed'],point=s['time'],price=last,floor=floor,score=score,weekly=trend,minute='未验证',reason=s['basis']))
 return out
def fetch_worker(code,day):
 import baostock as bs
 p=CACHE/(code+'.json'); old=json.loads(p.read_text()) if p.exists() else None
 if old and old[-1]['day']==day:return old
 lg=bs.login();
 if lg.error_code!='0':raise RuntimeError(lg.error_msg)
 try:
  start=(dt.date.fromisoformat(day)-dt.timedelta(days=850)).isoformat()
  def query(start):
   q=bs.query_history_k_data_plus(code,'date,open,high,low,close,amount,tradestatus,isST',start_date=start,end_date=day,frequency='d',adjustflag='2');out=[]
   if q.error_code!='0':raise RuntimeError(q.error_msg)
   while q.next():
    d,o,h,l,c,m,t,st=q.get_row_data()
    if t=='1' and all((o,h,l,c,m)):out.append(dict(day=d,open=float(o),high=float(h),low=float(l),close=float(c),amount=float(m),st=st))
   return out
  if old:
   new=query(old[max(0,len(old)-20)]['day']); lookup={r['day']:r for r in old}; overlap=[r for r in new if r['day'] in lookup]; valid=overlap and all(all(abs(r[k]-lookup[r['day']][k])<1e-6 for k in ('open','high','low','close')) for r in overlap)
   rows=sorted({r['day']:r for r in old+new}.values(),key=lambda r:r['day'])[-500:] if valid else query(start)[-500:]
  else:rows=query(start)[-500:]
  if rows and rows[-1]['day']==day:atomic(p,rows)
  return rows
 finally:bs.logout()
def universe():
    import baostock as bs

    lg = bs.login()
    if lg.error_code != '0':
        raise RuntimeError(lg.error_msg)

    try:
        now = dt.datetime.now(
            dt.timezone(dt.timedelta(hours=8))
        )
        today = now.date()

        if now.hour < 17:
            today -= dt.timedelta(days=1)

        q = bs.query_trade_dates(
            start_date=str(today - dt.timedelta(days=20)),
            end_date=str(today)
        )

        if q.error_code != '0':
            raise RuntimeError(q.error_msg)

        days = []

        while q.next():
            d, t = q.get_row_data()
            if t == '1':
                days.append(d)

        if not days:
            raise RuntimeError('empty trading calendar')

        day = days[-1]
        diagnostics = []

        for d in reversed(days[-5:]):
            q = bs.query_all_stock(day=d)
            out = []
            raw_count = 0

            while q.error_code == '0' and q.next():
                c, t, n = q.get_row_data()
                raw_count += 1

                if eligible(
                    c, n, CFG['star'], CFG['beijing']
                ):
                    out.append((c, n))

            diagnostics.append({
                'date': d,
                'raw_count': raw_count,
                'eligible_count': len(out),
                'error_code': q.error_code,
                'error_msg': q.error_msg
            })

            if out and q.error_code == '0':
                return day, out

        raise RuntimeError(
            'empty universe: ' + str(diagnostics)
        )

    finally:
        bs.logout()
def timed(args,seconds):
 r=subprocess.run([sys.executable,'-m','v600.main',*args],capture_output=True,text=True,timeout=seconds)
 if r.returncode:raise RuntimeError(f"{args[0]} exit {r.returncode}: {r.stderr[-4000:]} | stdout: {r.stdout[-2000:]}")
 return json.loads(r.stdout.splitlines()[-1])
def board_worker(kind):
 import akshare as ak
 names=(ak.stock_board_industry_name_em() if kind=='industry' else ak.stock_board_concept_name_em());result=[];errors=[]
 for _,r in names.iterrows():
  name=str(r['板块名称'])
  try:
   f=(ak.stock_board_industry_hist_em if kind=='industry' else ak.stock_board_concept_hist_em)(symbol=name,period='日k',start_date=(dt.date.today()-dt.timedelta(days=850)).strftime('%Y%m%d'),end_date=dt.date.today().strftime('%Y%m%d'),adjust='')
   rows=[dict(day=str(x['日期'])[:10],open=float(x['开盘']),high=float(x['最高']),low=float(x['最低']),close=float(x['收盘'])) for _,x in f.iterrows()];rows.sort(key=lambda x:x['day']); signals=candidates(rows)
   if signals:result.append(dict(name=name,code=str(r['板块代码']),signals=signals,bars=rows[-150:],structure=structure(rows)))
  except Exception as e:errors.append(name+': '+str(e)[:150])
  time.sleep(.35)
 return dict(items=result,errors=errors,total=len(names),date=str(dt.date.today()))
def scan():
 day,stocks=timed(['universe'],80);fingerprint=json.dumps(CFG,sort_keys=True);p=CACHE/'progress.json'; state=json.loads(p.read_text()) if p.exists() else {};state=state if state.get('day')==day and state.get('config')==fingerprint else dict(day=day,config=fingerprint,done={});done=state['done']; start=time.monotonic()
 def one(pair):
  c,n=pair
  try:
   rows=timed(['fetch',c,day],25)
   if not rows or rows[-1]['day']!=day:return c,dict(status='stale')
   if rows[-1]['st']=='1' or len(rows)<120 or rows[-1]['close']<CFG['min_price'] or sum(r['amount'] for r in rows[-20:])/20<CFG['min_amount']:return c,dict(status='filtered')
   ss=candidates(rows);return c,dict(status='ok',**(dict(name=n,code=c,signals=ss,bars=rows[-180:],structure=structure(rows)) if ss else {}))
  except Exception as e:return c,dict(status='failed',error=str(e)[:220])
 todo=[x for x in stocks if x[0] not in done]+[x for x in stocks if done.get(x[0],{}).get('status') in ('failed','stale')]
 for i in range(0,len(todo),100):
  if time.monotonic()-start>4200:break
  with ThreadPoolExecutor(max_workers=4) as ex:
   for c,r in ex.map(one,todo[i:i+100]):done[c]=r
  atomic(p,state)
 items=[r for c,r in done.items() if r.get('signals')];items.sort(key=lambda x:max(s['score'] for s in x['signals']),reverse=True)
 boards={}
 for k in ('industry','concept'):
  if CFG[k]:
   try:
    b=timed(['board',k],480);b['items']=[r for r in b['items'] if r['bars'][-1]['day']==day];boards[k]=b
   except Exception as e:boards[k]=dict(items=[],errors=[str(e)],total=None)
 atomic(OUT/'results.json',dict(day=day,config=CFG,total=len(stocks),attempted=len(done),ok=sum(r['status']=='ok' for r in done.values()),filtered=sum(r['status']=='filtered' for r in done.values()),failed=sum(r['status'] in ('failed','stale') for r in done.values()),items=items,boards=boards))
if __name__=='__main__':
 if len(sys.argv)==1:scan()
 elif sys.argv[1]=='universe':print(json.dumps(universe()))
 elif sys.argv[1]=='fetch':print(json.dumps(fetch_worker(*sys.argv[2:])))
 elif sys.argv[1]=='board':print(json.dumps(board_worker(sys.argv[2]),ensure_ascii=False))
