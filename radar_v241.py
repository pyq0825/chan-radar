"""End-of-day experimental scanner; uses the existing ranking and BaoStock interfaces."""
import os,json
from pathlib import Path
import pandas as pd
from engine_v20 import setups

def eligible(code,name):
    return len(code)==6 and code.startswith(('600','601','603','605','000','001','002','003','300','301')) and 'ST' not in name.upper() and '\u9000' not in name

def run():
    import radar_v16 as base
    import research_v22 as r
    from engine_v23 import PROFILES,update
    from engine_v24 import sell_evidence
    b=r.b; top=int(os.getenv('SCAN_TOP','100')); assert top in (100,200,500,1000,2000)
    base.r.TOP=top
    ranked=base.v.ranking('stock')['items']; pool={}
    for item in ranked:
        code=str(item['code']).zfill(6); name=str(item['name'])
        if eligible(code,name) and code not in pool: pool[code]=dict(name=name,rank=len(pool)+1,watch=False)
        if len(pool)>=top: break
    if not pool: raise RuntimeError('ranking unavailable')
    for code,name in [('000603','\u76db\u8fbe\u8d44\u6e90'),('002239','\u5965\u7279\u4f73')]:
        pool.setdefault(code,dict(name=name,rank=None))['watch']=True
    now=b.r.dt.datetime.now(b.r.ZoneInfo('Asia/Shanghai')); cutoff=now.date() if now.hour>=18 else now.date()-b.r.dt.timedelta(days=1)
    lg=b.r.bs.login()
    if lg.error_code!='0': raise RuntimeError(lg.error_msg)
    out=dict(top=top,rows=[],stocks=[],errors=[],ranked=len([v for v in pool.values() if v['rank']]),market_date=None)
    oldp,oldu=r.PROFILES,r.update; r.PROFILES=dict(PROFILES,baseline=PROFILES['A']); r.update=update
    try:
        cal=b.r.bs.query_trade_dates(start_date=str(cutoff-b.r.dt.timedelta(days=900)),end_date=str(cutoff)); dates=[]
        while cal.next():
            row=cal.get_row_data()
            if row[1]=='1':dates.append(row[0])
        if cal.error_code!='0' or len(dates)<270:raise RuntimeError('calendar unavailable')
        out['market_date']=dates[-1]; start=dates[-270]
        for n,(code,info) in enumerate(pool.items(),1):
            try:
                sym=('sh.' if code.startswith('6') else 'sz.')+code; d=b.fetch(sym,'d',start,dates[-1]); d=d.sort_values('date').reset_index(drop=True)
                if d.empty or str(d.date.iloc[-1].date())!=dates[-1]:raise ValueError('stale daily')
                # Only fetch expensive minute history for recent daily candidates or watchlist.
                candidate=any(setups(d[d.date<=pd.Timestamp(day)].tail(250).reset_index(drop=True))[0] for day in dates[-10:]); stock=dict(code=code,**info,price=float(d.close.iloc[-1]),sell=sorted(sell_evidence(d.tail(250).reset_index(drop=True))),minute=False)
                if candidate or info['watch']:
                    m=b.fetch(sym,'30',start,dates[-1]); x=r.evaluate(d,m,10,dates); stock['minute']=True; stock['valid_days']=x['variants']['A']['valid']; stock['minute_chart']=x['minute_chart'] if info['watch'] else None
                    if stock['valid_days']==0:raise ValueError('no valid cross-period days')
                    for k in PROFILES:
                        for t in x['variants'][k]['tracks']:
                            out['rows'].append(dict(code=code,**info,path=k,signal=t['signal'],status=t['status'],origin=t['origin'],trigger=t.get('trigger'),invalid=t['invalid'],confirm_time=t.get('confirm_time'),buy_date=t['buy_date'],price=stock['price'],cost=t.get('cost'),lifecycle=t.get('lifecycle',[])))
                out['stocks'].append(stock)
            except Exception as e:out['errors'].append(dict(code=code,**info,error=str(e)))
            print(f'{n}/{len(pool)} {code}',flush=True)
    finally:r.PROFILES=oldp;r.update=oldu;b.r.bs.logout()
    if not out['stocks']:raise RuntimeError('no valid stocks')
    out['requested']=len(pool); out['coverage']=len(out['stocks'])/len(pool); p=Path('site/radar_v241.json'); p.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    # Preserve the first daily snapshot for prospective comparison; not a historical rank backtest.
    h=Path('site/history_v241');h.mkdir(exist_ok=True); f=h/(dates[-1]+'-'+str(top)+'.json')
    if not f.exists():f.write_text(p.read_text(),encoding='utf-8')
if __name__=='__main__':run()
