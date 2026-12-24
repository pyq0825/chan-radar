# Drop-in runner for existing radar_v13.py; preserve cache keys and engine.
import json
import pandas as pd
import radar_v13 as r
from concurrent.futures import ThreadPoolExecutor

def stock_pool():
    for name, api in [('Sina','stock_zh_a_spot_sina'),('Sina legacy','stock_zh_a_spot'),('EM','stock_zh_a_spot_em')]:
        try:
            d=r.call(getattr(r.ak,api)).rename(columns={'代码':'code','名称':'name','成交额':'amount','symbol':'code'})
            d['code']=d.code.astype(str).str.extract(r'(\d{6})')[0]
            d['amount']=pd.to_numeric(d.amount,errors='coerce')
            d=d[d.code.str.match(r'^(600|601|603|605|000|001|002|003|300|301)',na=False)&~d.name.astype(str).str.contains('ST|退',case=False)&(d.amount>0)].drop_duplicates('code').sort_values('amount',ascending=False)
            if len(d)<2000: raise ValueError('incomplete ranking')
            print('HEAT_SOURCE',name,len(d),flush=True); return d.head(r.TOP).to_dict('records')
        except Exception as e: print('POOL_ERROR',api,e,flush=True)
    raise RuntimeError('Stock ranking unavailable; scan stopped before board history requests')

def board_pool():
    for source in ['THS','EM']:
        try:
            frames=[]
            for kind in ['industry','concept']:
                if source=='THS':
                    d=r.call(getattr(r.ak,'stock_fund_flow_'+kind+'_ths'),symbol='即时')
                    name=next(c for c in ['行业','概念','板块','板块名称'] if c in d.columns)
                    d=d.assign(heat=pd.to_numeric(d['流入资金'],errors='coerce').abs()+pd.to_numeric(d['流出资金'],errors='coerce').abs())
                    d=d.rename(columns={name:'name'}); d['code']=d.name
                else:
                    d=r.call(getattr(r.ak,f'stock_board_{kind}_name_em')).rename(columns={'板块名称':'name','板块代码':'code','成交额':'heat'})
                d['heat']=pd.to_numeric(d.heat,errors='coerce'); d=d[d.heat>0].drop_duplicates('name'); d['kind']=kind
                if len(d)<10: raise ValueError('incomplete board ranking')
                frames.append(d[['name','code','heat','kind']])
            d=pd.concat(frames).sort_values('heat',ascending=False).head(100)
            if len(d)<100: raise ValueError('fewer than 100 ranked boards')
            print('BOARD_POOL',source,'flow proxy' if source=='THS' else 'turnover',d.kind.value_counts().to_dict(),flush=True)
            return source,d.to_dict('records')
        except Exception as e: print('BOARD_POOL_ERROR',source,e,flush=True)
    raise RuntimeError('No reliable board ranking; refusing arbitrary first 100')

def boards(source,items):
    rows=[]; reports=[]; memberships={}
    for kind in ['industry','concept']:
        group=[m for m in items if m['kind']==kind]; valid=hits=bad=0
        for i,m in enumerate(group,1):
            name=m['name']; code=str(m['code'])
            try:
                if source=='THS':
                    fetch=lambda s:r.call(getattr(r.ak,f'stock_board_{kind}_index_ths'),symbol=name,start_date=s,end_date=r.END)
                else:
                    fetch=lambda s:r.call(getattr(r.ak,f'stock_board_{kind}_hist_em'),symbol=name,start_date=s,end_date=r.END,adjust='')
                d,h=r.cached(source+kind+code,fetch); sig=r.analyze(d,dict(code=code,name=name,kind=kind)); rows+=sig; valid+=1; hits+=int(h); bad=0
                if sig and source=='EM':
                    try:
                        c=r.call(getattr(r.ak,f'stock_board_{kind}_cons_em'),symbol=name); memberships[name]=set(c['代码'].astype(str).str.zfill(6))
                    except Exception as e: print('MEMBERSHIP_ERROR',name,e,flush=True)
            except Exception as e: bad+=1; print('BOARD_ERROR',name,e,flush=True)
            print(f'PROGRESS {kind} {i}/{len(group)} valid={valid} cache={hits}',flush=True)
            if bad>=12: break
        reports.append(dict(kind=kind,total=len(group),valid=valid,cache=hits,source=source))
    return rows,reports,memberships

def main():
    import time

    for attempt in range(3):
        try:
            pool = stock_pool()
            break
        except Exception as e:
            print(f"STOCK_POOL_RETRY {attempt + 1}/3: {e}")
            if attempt == 2:
                raise
            time.sleep(30 * (attempt + 1))

    source, items = board_pool()
    r.pool = lambda: pool
    if r.MODE=='probe':
        items=[next(m for m in items if m['kind']==k) for k in ['industry','concept'] if any(m['kind']==k for m in items)]
    with ThreadPoolExecutor(max_workers=2) as ex:
        a=ex.submit(r.stocks); b=ex.submit(boards,source,items); sr,report=a.result(); br,reports,members=b.result()
    for row in sr:
        row['resonance']=[n for n,c in members.items() if row['code'] in c]; row['membership_checked']=len(members)
    reports=[report]+reports; print('SCAN_SUMMARY',reports,flush=True)
    if any(x['total'] and x['valid']/x['total']<.8 for x in reports): raise RuntimeError('PUBLISH_BLOCKED: coverage below 80%')
    if r.MODE=='probe': return
    r.Path('site/data.json').write_text(json.dumps(dict(rows=sr+br,reports=reports,updated=r.dt.datetime.now(r.ZoneInfo('Asia/Shanghai')).isoformat(),top=r.TOP,board_top=100,board_heat='flow proxy' if source=='THS' else 'turnover'),ensure_ascii=False,default=str),encoding='utf8')
if __name__=='__main__': main()
