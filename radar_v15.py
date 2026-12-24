import json, os, time, math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import radar_v13 as r
import radar_v14 as v

TARGET=os.getenv('TARGET','all')
KINDS={'all':['stock','industry','concept'],'stock':['stock'],'boards':['industry','concept'],'industry':['industry'],'concept':['concept']}
STATE=Path('site/data.json')

def now(): return r.dt.datetime.now(r.ZoneInfo('Asia/Shanghai')).isoformat()
def retry(fn):
    for i in range(2):
        try: return fn()
        except Exception as e:
            print('RETRY',str(e),flush=True)
            if i: raise
            time.sleep(15)

def ranking(kind):
    p=r.CACHE/('rank15_'+kind+'.json')
    try:
        if kind=='stock':
            # Store the full filtered pool, not the current top N.
            old=r.TOP; r.TOP=100000
            try: items=retry(v.stock_pool)
            finally: r.TOP=old
            source='stock turnover'
        else:
            errors=[]
            for source in ['THS','EM']:
                try:
                    if source=='THS':
                        api=getattr(r.ak,'stock_fund_flow_'+kind+'_ths')
                        d=r.call(api,symbol='即时'); name=next(c for c in ['行业','概念','板块','板块名称'] if c in d.columns)
                        d=d.assign(heat=pd.to_numeric(d['流入资金'],errors='coerce').abs()+pd.to_numeric(d['流出资金'],errors='coerce').abs()).rename(columns={name:'name'}); d['code']=d.name
                    else:
                        d=r.call(getattr(r.ak,'stock_board_'+kind+'_name_em')).rename(columns={'板块名称':'name','板块代码':'code','成交额':'heat'})
                    d['heat']=pd.to_numeric(d.heat,errors='coerce'); d=d[d.heat>0].drop_duplicates('name').sort_values('heat',ascending=False)
                    if len(d)<50: raise ValueError('fewer than 50 ranked boards')
                    d['kind']=kind; items=d[['name','code','kind','heat']].to_dict('records'); break
                except Exception as e: errors.append(str(e)); print('BOARD_RANK_ERROR',kind,source,e,flush=True)
            else: raise RuntimeError('; '.join(errors))
        obj=dict(items=items,source=source,rank_time=now()); p.write_text(json.dumps(obj,ensure_ascii=False,default=str),encoding='utf8')
    except Exception:
        if not p.exists(): raise
        obj=json.loads(p.read_text(encoding='utf8'))
        age=(r.dt.datetime.now(r.ZoneInfo('Asia/Shanghai'))-r.dt.datetime.fromisoformat(obj['rank_time'])).total_seconds()/86400
        if age>7: raise RuntimeError('ranking cache older than 7 days')
        print('RANK_CACHE',kind,obj['rank_time'],flush=True)
        obj['rank_cached']=True
    return obj

def group(kind):
    rank=ranking(kind); items=rank['items'][:r.TOP if kind=='stock' else 50]; source=rank['source']
    if kind=='stock':
        r.pool=lambda:items
        rows,report=r.stocks(); members={}
    else:
        if r.MODE=='probe': items=items[:1]
        rows=[]; members={}; valid=hits=bad=0; dates=[]
        for i,m in enumerate(items,1):
            name=m['name']; code=str(m['code'])
            try:
                if source=='THS': fetch=lambda s:r.call(getattr(r.ak,'stock_board_'+kind+'_index_ths'),symbol=name,start_date=s,end_date=r.END)
                else: fetch=lambda s:r.call(getattr(r.ak,'stock_board_'+kind+'_hist_em'),symbol=name,start_date=s,end_date=r.END,adjust='')
                d,h=retry(lambda:r.cached(source+kind+code,fetch)); sig=r.analyze(d,dict(code=code,name=name,kind=kind)); rows.extend(sig); valid+=1; hits+=int(h); bad=0; dates.append(str(d.date.iloc[-1]))
                if sig and source=='EM':
                    try:
                        c=r.call(getattr(r.ak,'stock_board_'+kind+'_cons_em'),symbol=name); members[name]=list(c['代码'].astype(str).str.zfill(6))
                    except Exception as e: print('MEMBERSHIP_ERROR',name,e,flush=True)
            except Exception as e: bad+=1; print('BOARD_ERROR',name,e,flush=True)
            print('PROGRESS',kind,i,len(items),'valid=',valid,'cache=',hits,flush=True)
            if bad>=5: break
        report=dict(kind=kind,total=len(items),valid=valid,cache=hits,source=source,market_date=min(dates) if dates else None)
    if not report['total'] or report['valid']/report['total']<.8: raise RuntimeError('coverage below 80%: '+str(report))
    report.update(updated=now(),rank_time=rank['rank_time'],rank_cached=rank.get('rank_cached',False),status='updated'); return rows,report,members

def safe(kind):
    try: return group(kind),None
    except Exception as e: print('GROUP_FAILED',kind,e,flush=True); return None,str(e)

def merge(old,results,stamp,top):
    groups=old.get('groups',{}).copy()
    for k,(result,error) in results.items():
        if result:
            rows,report,members=result; groups[k]=dict(rows=rows,report=report,members=members,top=top if k=='stock' else 50)
        elif k in groups:
            g=groups[k].copy(); g['report']=dict(g['report'],status='retained',error=error); groups[k]=g
        else: groups[k]=dict(rows=[],members={},report=dict(kind=k,total=0,valid=0,cache=0,status='unavailable',error=error))
    rows=[]; reports=[]
    for k in ['stock','industry','concept']:
        if k not in groups: continue
        g=groups[k]; reports.append(g['report']); rows.extend(dict(x,resonance=[]) for x in g['rows'])
    # Only match same-run fresh results; never imply stale membership is current.
    if results.get('stock',(None,None))[0]:
        membership={}
        for k in ['industry','concept']:
            result=results.get(k,(None,None))[0]
            if result: membership.update(result[2])
        for row in rows:
            if row['kind']=='stock': row['resonance']=[n for n,c in membership.items() if row['code'] in c]
    return dict(groups=groups,rows=rows,reports=reports,updated=stamp,top=groups.get('stock',{}).get('top',top),board_top=100)

def main():
    selected=KINDS[TARGET]; old={}
    if STATE.exists():
        old=json.loads(STATE.read_text(encoding='utf8'))
        if 'groups' not in old: old={}
    # Only one board worker, independent of stock network requests.
    def run_boards(): return {k:safe(k) for k in selected if k!='stock'}
    with ThreadPoolExecutor(max_workers=2) as ex:
        b=ex.submit(run_boards); a=ex.submit(safe,'stock') if 'stock' in selected else None
        results=b.result();
        if a: results['stock']=a.result()
    if r.MODE=='probe':
        if any(not x[0] for x in results.values()): raise RuntimeError('probe incomplete')
        return
    if not any(x[0] for x in results.values()): raise RuntimeError('No successful group; keep previous website')
    data=merge(old,results,now(),r.TOP); STATE.parent.mkdir(exist_ok=True); STATE.write_text(json.dumps(data,ensure_ascii=False,default=str),encoding='utf8')
if __name__=='__main__': main()
