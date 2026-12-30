import json,sys
from pathlib import Path
from chan_core_v320 import Bar,analyze
import v320_market as market
ROOT=Path(__file__).resolve().parent

def main():
    cache=ROOT/'.cache_v297';cache.mkdir(exist_ok=True);results={}
    for code in market.INDICES:
        frame,status=market.load_index(code,cache)
        results[code]={'status':status,'analysis':None if frame is None else analyze([Bar(str(t.date()),float(r.high),float(r.low)) for t,r in frame.iterrows()],closes=[(str(t.date()),float(r.close)) for t,r in frame.iterrows()])}
    (ROOT/'site').mkdir(exist_ok=True)
    (ROOT/'site/research_v320.json').write_text(json.dumps(results,ensure_ascii=False,allow_nan=False),encoding='utf8')
if __name__=='__main__':main()
