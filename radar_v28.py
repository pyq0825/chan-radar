import json,html
from pathlib import Path
from engine_v28 import analyze

def run():
    import radar_v271
    radar_v271.run()
    publish()

def publish():
    p=Path('site');d=json.loads((p/'radar_v271.json').read_text());out={}
    for code,charts in d['charts'].items():
        out[code]={f:analyze(ch['bars']) for f,ch in charts.items() if ch and ch.get('bars')}
    (p/'structure_v28.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    h=(p/'radar_v271.html').read_text(encoding='utf-8').replace('V2.7.1','V2.8');h=h.replace('</body>','<script src="structure_v28.js"></script></body>') if '</body>' in h else h+'<script src="structure_v28.js"></script>'
    (p/'radar_v28.html').write_text(h,encoding='utf-8');(p/'structure_v28.js').write_text(Path('structure_v28.js').read_text(encoding='utf-8'),encoding='utf-8')
if __name__=='__main__':run()
