import json,os,time
from pathlib import Path
from cache_v27 import Cache

def run():
    import research_v22 as r
    import radar_v26
    t=time.monotonic();original=r.b.fetch;c=Cache(original,mode=os.getenv('CACHE_MODE','auto'),audit=int(os.getenv('CACHE_AUDIT','5')));r.b.fetch=c
    try:radar_v26.run()
    finally:r.b.fetch=original
    p=Path('site/radar_v26.json');d=json.loads(p.read_text(encoding='utf-8'));d['performance']=dict(c.stats,total_seconds=time.monotonic()-t,mode=c.mode);d['cache_audits']=c.audits;d['fetch_diagnostics']=c.errors;Path('site/radar_v27.json').write_text(json.dumps(d,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    # Reuse deployed V2.6 components; no change to its code.
    html=Path('site/radar_v26.html').read_text(encoding='utf-8').replace('V2.6','V2.7').replace('chart_v26.js','chart_v27.js');html=html.replace('<main>','<section><h2>扫描性能与缓存验证</h2><div id="perf"></div><div id="audit"></div><details><summary>行情请求异常与重试</summary><div id="diagnostics"></div></details></section><main>');Path('site/radar_v27.html').write_text(html,encoding='utf-8');js=Path('site/chart_v26.js').read_text(encoding='utf-8').replace('radar_v26.json','radar_v27.json');js += "\nfetch('radar_v27.json',{cache:'no-store'}).then(r=>r.json()).then(d=>{const n={requests:'行情请求',full:'完整请求',incremental:'增量合并',rebuild:'重建',retries:'重试',download_rows:'下载K线数',download_seconds:'下载秒数',total_seconds:'总耗时秒数',audit_pass:'完整对照通过',audit_fail:'完整对照不一致',mode:'缓存模式'};table('perf',['指标','数值'],Object.entries(d.performance).map(([k,v])=>[n[k]||k,v]));table('audit',['股票','周期','完整行情对照'],d.cache_audits.map(a=>[a.code,a.freq,a.equal?'一致':'不一致，已采用完整行情']));table('diagnostics',['股票','周期','起止','尝试','异常'],d.fetch_diagnostics.map(e=>[e.code,e.freq,e.start+' / '+e.end,e.attempt,e.error]))}).catch(e=>q('perf').textContent=e.message);\n";Path('site/chart_v27.js').write_text(js,encoding='utf-8')
if __name__=='__main__':run()
