"""V1.2 entry point. Requires the V1.1 scan.py and existing engine.py."""
import os
import pandas as pd

PREFIX=('600','601','603','605','000','001','002','003','300','301')
DROP=1000

def rank_pool(raw, minimum=3000):
    d=raw.rename(columns={'代码':'code','名称':'name','成交额':'amount'}).copy()
    d=d[['code','name','amount']].dropna(subset=['code','name'])
    d['code']=d.code.astype(str).str.extract(r'([0-9]{6})$',expand=False)
    d=d[d.code.str.startswith(PREFIX,na=False)&~d.name.astype(str).str.contains('ST|退',case=False,regex=True,na=False)]
    d=d.drop_duplicates('code').copy()
    if len(d)<minimum:raise ValueError(f'Incomplete quote universe: {len(d)} < {minimum}')
    d['amount']=pd.to_numeric(d.amount,errors='coerce')
    unknown=int(d.amount.isna().sum())
    if unknown>len(d)*.05:raise ValueError(f'Too many unknown turnover values: {unknown}')
    d=d[d.amount.notna() & (d.amount>=0)].sort_values(['amount','code'],ascending=[False,True])
    if len(d)<=DROP or (d.amount>0).sum()<=DROP:raise ValueError('Insufficient valid turnover data; no ranking published')
    selected=d.iloc[:-DROP].copy()
    selected['heat_rank']=range(1,len(selected)+1)
    print('POOL_FILTER',f'eligible_with_amount={len(d)}',f'unknown_or_invalid_excluded={unknown}',f'bottom_removed={DROP}',f'selected={len(selected)}',flush=True)
    return selected

def run():
    import scan as base
    import akshare as ak
    rank_cache={}; pool_info={}
    def new_list():
        for source,fn in [('Sina turnover',ak.stock_zh_a_spot),('EM turnover',ak.stock_zh_a_spot_em)]:
            try:
                u=rank_pool(base.attempt(source,fn));rank_cache.update({r.code:int(r.heat_rank) for _,r in u.iterrows()});pool_info.update(source=source,selected=len(u));print('HEAT_SOURCE',source,'turnover proxy, not popularity rank',flush=True);return u[['code','name']]
            except Exception as e:print('HEAT_FAILED',source,str(e),flush=True)
        raise RuntimeError('No complete turnover ranking; refusing to scan unfiltered stocks')
    original=base.record
    def record(kind,code,name,d,source,report):
        original(kind,code,name,d,source,report)
        if kind=='stock' and pool_info:
            report['status']=f"Main boards + ChiNext; turnover proxy ({pool_info['source']}); bottom 1000 excluded"
            for row in reversed(base.rows):
                if row.get('code')!=code or row.get('kind')!=kind:break
                row['heat_rank']=rank_cache.get(code)
    base.stock_list=new_list
    base.record=record
    if base.PROBE:
        try:new_list()
        except Exception as e:print('POOL_PROBE_FAILED',str(e),flush=True)
    base.main()
    if base.PROBE and not pool_info:raise SystemExit('POOL_PROBE_FAILED: turnover ranking unavailable')
if __name__=='__main__':run()
