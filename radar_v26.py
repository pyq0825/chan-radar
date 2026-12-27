import json,os
from pathlib import Path
from signals_v26 import compare

def enrich(data):
    for code,periods in data.get('charts',{}).items():
        for period,ch in periods.items():
            b=ch['bars']; pens=ch.get('pens',[])
            for i,z in enumerate(ch.get('zones',[]),1):
                z['label']='Z'+str(i)
                # Actual displayed bar extrema, not strict recursive GG/DD.
                segment=b[max(0,z['start']):z['end']+1]
                if segment:z['range_high']=max(x[2] for x in segment);z['range_low']=min(x[3] for x in segment)
            if pens:
                p=pens[-1]; tail=b[p['i']+1:]
                if tail:
                    up=p['t']=='L'; j=(max if up else min)(range(len(tail)),key=lambda j:tail[j][2 if up else 3]);ch['unfinished']=dict(start=p['i'],end=p['i']+1+j,a=p['price'],b=tail[j][2 if up else 3])
    return data

def run():
    import radar_v25
    radar_v25.run()
    data=enrich(json.loads(Path('site/radar_v25.json').read_text(encoding='utf-8')))
    p=Path('site/state_v26.json'); state=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    state=compare(data,state); data['events']=[e for e in state['events'] if e['day']==data['market_date']];data['baseline_day']=state['baseline_day']
    for target,obj in [(Path('site/radar_v26.json'),data),(p,state)]:
        temp=target.with_suffix('.tmp');temp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(temp,target)
if __name__=='__main__':run()
