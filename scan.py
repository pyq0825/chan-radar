import json,time,os
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import akshare as ak
from engine import normalize,scan
from pathlib import Path
now=datetime.now(ZoneInfo('Asia/Shanghai')); start=(now.date()-timedelta(days=240)).strftime('%Y%m%d'); end=now.strftime('%Y%m%d'); rows=[]; reports=[]
for kind in ['stock','industry','concept']:
    report={'kind':kind,'total':0,'valid':0,'errors':0,'status':'ok'};reports.append(report)
    try:
        if kind=='stock': u=ak.stock_info_a_code_name().rename(columns={'code':'code','name':'name'})
        else:u=(ak.stock_board_industry_name_em() if kind=='industry' else ak.stock_board_concept_name_em()).rename(columns={'板块代码':'code','板块名称':'name'})
        if kind=='stock':u=u[~u.name.str.contains('ST|退市',case=False,regex=True,na=False)]
        report['total']=len(u)
        consecutive=0
        for _,r in u.iterrows():
            code=str(r.code).zfill(6) if kind=='stock' else str(r.code); name=str(r['name'])
            try:
                if kind=='stock':d=ak.stock_zh_a_hist(symbol=code,start_date=start,end_date=end,adjust='qfq',timeout=12)
                else:d=(ak.stock_board_industry_hist_em if kind=='industry' else ak.stock_board_concept_hist_em)(symbol=name,start_date=start,end_date=end,period='日k',adjust='')
                d=normalize(d)
                if now.hour<15:d=d[d.time.dt.date<now.date()].reset_index(drop=True)
                if len(d)<45:raise ValueError('insufficient bars')
                for x in scan(d):rows.append(dict(code=code,name=name,kind=kind,**x))
                report['valid']+=1;consecutive=0
            except Exception as e:
                report['errors']+=1;consecutive+=1;print(code,str(e)[:150],flush=True)
                if consecutive>=15:report['status']='stopped after repeated errors';break
            time.sleep(.6)
    except Exception as e:report['status']=str(e)[:200]
    print(report,flush=True)
Path('site/data.json').write_text(json.dumps({'updated':now.isoformat(),'reports':reports,'rows':rows},ensure_ascii=False,allow_nan=False),encoding='utf-8')
