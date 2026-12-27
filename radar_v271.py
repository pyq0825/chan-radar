"""Upgrade V2.7 without changing existing signal algorithms."""
import os,json,time,html,re
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
import pandas as pd

SITE=Path('site')
def read(name,default=None):
    p=SITE/name
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default

def write(name,obj):
    p=SITE/name;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(tmp,p)

def group_key(r):
    # Conservative display grouping. Not a claim of identical underlying daily setup.
    return tuple(str(r.get(k,'')) for k in ('code','signal','buy_date','invalid'))

def group_events(events,rows,prior):
    by={(r['code'],r['path'],r['signal'],str(r.get('buy_date',''))):r for r in rows}; groups={}
    known=set(prior.get('codes',[])); baseline=not prior.get('day')
    for e in events:
        k=e.get('kind'); parts=e.get('id','').split('|'); reg=parts[3] if len(parts)>4 else ''; r=by.get((e['code'],e.get('path'),e.get('signal'),reg)); confirm=str((r or {}).get('confirm_time') or '')[:10]
        if baseline:continue
        if k=='new_candidate':k='first_seen_stock' if e['code'] not in known else ('registered_today' if reg[:10]==e['day'] else 'first_seen_history')
        if k=='new_confirmation':k='confirmed_today' if confirm==e['day'] else 'historical_confirmation'
        key=(e['day'],e['code'],e.get('signal'),reg,k,str((r or {}).get('invalid','')))
        if key not in groups:groups[key]=dict(e,kind=k,paths=[])
        if e.get('path') and e['path'] not in groups[key]['paths']:groups[key]['paths'].append(e['path'])
    out=list(groups.values())
    for e in out:e['path']='/'.join(sorted(e.pop('paths')))
    return out

def chart_job(task):
    code,freq,frame=task
    try:
        from radar_v25 import chart
        return code,freq,chart(frame),None
    except Exception as e:return code,freq,None,str(e)

def optimized_scan(stats):
    import radar_v241 as base
    import research_v22 as r
    fetch=r.b.fetch; captured={}; t=time.monotonic()
    def capture(code,freq,*a,**kw):
        d=fetch(code,freq,*a,**kw)
        captured[(code.split('.')[-1],str(freq))]=d.tail(320).copy()
        return d
    r.b.fetch=capture
    try:base.run()
    finally:r.b.fetch=fetch
    data=read('radar_v241.json');from radar_v25 import decorate
    data['rows']=[decorate(x) for x in data['rows']]; keep={x['code'] for x in data['rows']}|{x['code'] for x in data['stocks'] if x['watch'] or x['sell']};tasks=[(c,f,d) for (c,f),d in captured.items() if c in keep];data['charts']={};data['chart_errors']={};stats['scan_before_charts_seconds']=time.monotonic()-t;stats['chart_jobs']=len(tasks);stats['charts_skipped']=len(captured)-len(tasks);t=time.monotonic();workers=max(1,min(4,int(os.getenv('CHART_WORKERS','2'))));stats['chart_workers']=workers
    def consume(results):
        for c,f,ch,e in results:
            if e:data['chart_errors'].setdefault(c,{})[f]=e
            else:data['charts'].setdefault(c,{})[f]=ch
    if workers>1 and len(tasks)>1:
        try:
            with ProcessPoolExecutor(max_workers=workers) as pool:consume(pool.map(chart_job,tasks,chunksize=2))
        except Exception:
            stats['chart_parallel_fallback']=1;consume(map(chart_job,tasks))
    else:consume(map(chart_job,tasks))
    stats['chart_seconds']=time.monotonic()-t;write('radar_v25.json',data)

def raw_diagnostics(fetch,bs,records):
    # Diagnose rejected data without bypassing existing quality checks. Limit extra requests.
    def wrapped(code,freq,start,end):
        try:return fetch(code,freq,start,end)
        except Exception as e:
            key=(code,freq)
            if 'invalid OHLCV' in str(e) and key not in records and len(records)<40:
                records[key]=[]
                try:
                    fields='date,open,high,low,close,volume' if freq=='d' else 'date,time,open,high,low,close,volume';rs=bs.query_history_k_data_plus(code,fields,start_date=str(start),end_date=str(end),frequency=freq,adjustflag='2');rows=[]
                    while rs.next():rows.append(rs.get_row_data())
                    if rs.error_code!='0':raise ValueError(rs.error_msg)
                    from quality_v271 import diagnose
                    records[key]=diagnose(rows,fields.split(',')) or [dict(reason='raw values passed basic checks; upstream rejected data')]
                except Exception as err:records[key]=[dict(reason=str(err))]
            raise
    return wrapped

def table(head,rows):
    esc=lambda x:html.escape(str(x if x is not None else '-'))
    return '<table><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'

def publish(d):
    names={'requests':'\u884c\u60c5\u8bf7\u6c42','full':'\u5b8c\u6574\u8bf7\u6c42','incremental':'\u589e\u91cf\u5408\u5e76','rebuild':'\u91cd\u5efa','retries':'\u91cd\u8bd5','download_rows':'\u4e0b\u8f7dK\u7ebf\u6570','download_seconds':'\u4e0b\u8f7d\u79d2\u6570','total_seconds':'\u603b\u8017\u65f6\u79d2\u6570','audit_pass':'\u5bf9\u7167\u901a\u8fc7','audit_fail':'\u5bf9\u7167\u4e0d\u4e00\u81f4','mode':'\u6a21\u5f0f','chart_jobs':'\u56fe\u8868\u4efb\u52a1','charts_skipped':'\u7701\u7565\u975e\u5019\u9009\u56fe\u8868','chart_seconds':'\u56fe\u8868\u79d2\u6570','chart_workers':'\u56fe\u8868\u8fdb\u7a0b','scan_before_charts_seconds':'\u56fe\u8868\u524d\u626b\u63cf\u79d2\u6570','cache_restored':'\u7f13\u5b58\u6062\u590d'}
    p=table(['\u6307\u6807','\u6570\u503c'],[[names.get(k,k),round(v,2) if isinstance(v,float) else v] for k,v in d['performance'].items()]);a=table(['\u80a1\u7968','\u5468\u671f','\u5bf9\u7167'],[[x['code'],x['freq'],'\u4e00\u81f4' if x['equal'] else '\u4e0d\u4e00\u81f4\uff0c\u91cd\u5efa'] for x in d.get('cache_audits',[])]);r=table(['\u80a1\u7968','\u5468\u671f','\u539f\u59cb\u5f02\u5e38'],[[x['code'],x['freq'],json.dumps(x['issues'],ensure_ascii=False)] for x in d['raw_diagnostics']]);
    h=(SITE/'radar_v26.html').read_text(encoding='utf-8').replace('V2.6','V2.7.1').replace('chart_v26.js','chart_v271.js');h=h.replace('</head>','<style>@media(min-width:901px){main{align-items:start}.left{max-height:760px;overflow:auto}}#perf table{width:auto;min-width:60%}#diag td{overflow-wrap:anywhere;white-space:normal}.item{white-space:normal}</style></head>');h=h.replace('<main>','<section><h2>\u626b\u63cf\u6027\u80fd\u4e0e\u7f13\u5b58\u9a8c\u8bc1</h2><div id="perf">'+p+'</div><details><summary>\u5b8c\u6574\u884c\u60c5\u5bf9\u7167</summary>'+a+'</details><details id="diag"><summary>\u539f\u59cbOHLCV\u5f02\u5e38\u8bca\u65ad</summary>'+r+'</details></section><main>');h=h.replace('<h3>\u6d3b\u8dc3\u5019\u9009</h3>','<label>\u6392\u540d\u8303\u56f4 <select id="ranklimit"><option value="0">\u5168\u90e8\u5df2\u626b\u63cf</option><option>100</option><option>200</option><option>500</option><option>1000</option><option>2000</option></select></label><h3>\u6d3b\u8dc3\u5019\u9009</h3>');h=h.replace('<option>A</option>','<option value="all">\u5408\u5e76\u8def\u5f84</option><option>A</option>');(SITE/'radar_v271.html').write_text(h,encoding='utf-8')
    js=(SITE/'chart_v26.js').read_text(encoding='utf-8').replace('radar_v26.json','radar_v271.json');start=js.index('function lists(){');end=js.index('function range(){',start);js=js[:start]+(Path(__file__).with_name('lists_v271.js').read_text(encoding='utf-8'))+'\n'+js[end:];js=js.replace('const label=x=>','Object.assign(zh,{first_seen_stock:"\u65b0\u8986\u76d6\u80a1\u7968\u9996\u6b21\u53d1\u73b0",registered_today:"\u5f53\u65e5\u767b\u8bb0\u5019\u9009",first_seen_history:"\u9996\u6b21\u53d1\u73b0\u5386\u53f2\u5019\u9009",confirmed_today:"\u5f53\u65e5\u786e\u8ba4",historical_confirmation:"\u53d1\u73b0\u5386\u53f2\u786e\u8ba4"});const label=x=>');js=js.replace('q(\'search\').oninput=q(\'path\').onchange=q(\'type\').onchange','q(\'ranklimit\').onchange=q(\'search\').oninput=q(\'path\').onchange=q(\'type\').onchange');js=js.replace('d.baseline_day===d.market_date','d.v271_baseline');(SITE/'chart_v271.js').write_text(js,encoding='utf-8')

def run():
    import radar_v27,radar_v25,research_v22 as r
    prior=read('state_v271.json',{});stats={};records={};original_scan=radar_v25.run;original_fetch=r.b.fetch;radar_v25.run=lambda:optimized_scan(stats);r.b.fetch=raw_diagnostics(original_fetch,r.b.r.bs,records)
    try:radar_v27.run()
    finally:radar_v25.run=original_scan;r.b.fetch=original_fetch
    d=read('radar_v27.json');d['performance'].update(stats,cache_restored=os.getenv('CACHE_RESTORED','unknown'));d['raw_diagnostics']=[dict(code=c,freq=f,issues=v) for (c,f),v in records.items()];d['v271_baseline']=not prior.get('day');d['events']=group_events(d.get('events',[]),d['rows'],prior);write('radar_v271.json',d);publish(d);write('state_v271.json',dict(day=d['market_date'],codes=sorted(set(prior.get('codes',[]))|{x['code'] for x in d['stocks']})))
if __name__=='__main__':run()
