import unittest,math
from chan_core_v330 import Bar,analyze,confirmed_pivots,Pivot
class Tests(unittest.TestCase):
 def test_prefix(self):
  # Synthetic fixture tests causal stability only, not market performance.
  bars=[Bar(f'{i:04}',100+10*math.sin(i/4)+i*.01+1,100+10*math.sin(i/4)+i*.01-1) for i in range(360)]
  full=analyze(bars)
  self.assertGreater(len(full['levels'][0]['pivots']),4)
  for n in (50,100,150,250):
   old=analyze(bars[:n]);cut=bars[n-1].time
   for a,b in zip(old['levels'],full['levels']):
    for k in ('pivots','strokes','zones','signals','segments','movement_events','divergences','trade_points','trade_groups','trade_audit'):
     self.assertEqual(a[k],[x for x in b[k] if x['confirmed']<=cut])
 def test_empty(self):self.assertEqual(analyze([])['levels'][0]['pivots'],[])
 def test_pending(self):
  p=[Pivot('bottom',10,0,'0','1'),Pivot('bottom',9,2,'2','3'),Pivot('top',15,6,'6','7')];r=confirmed_pivots(p);self.assertEqual(len(r),1);self.assertEqual(r[0].price,9);self.assertEqual(r[0].confirmed,'7')
 def test_structure(self):
  from chan_core_v330 import structures
  prices=[10,20,12,18,23,25,22,27];p=[Pivot('bottom' if i%2==0 else 'top',v,i*4,str(i),str(i+1)) for i,v in enumerate(prices)]
  z=structures(p);self.assertGreater(len(z['zones']),0);self.assertEqual(len(z['strokes']),7)
 def test_market_missing(self):
  from unittest.mock import patch
  import research_v330 as m,json
  from tempfile import TemporaryDirectory
  from pathlib import Path
  with TemporaryDirectory() as folder,patch.object(m,'ROOT',Path(folder)),patch.object(m.market,'load_index',return_value=(None,'unavailable')):
   m.main();d=json.loads((Path(folder)/'site/research_v330.json').read_text());self.assertEqual(len(d),4);self.assertTrue(all(x['analysis'] is None for x in d.values()))

 def test_features(self):
  from chan_core_v330 import feature_turn,segments
  self.assertEqual(feature_turn([dict(low=1,high=3,pivot=1),dict(low=2,high=5,pivot=3),dict(low=1,high=4,pivot=5)],'up'),(3,False))
  self.assertEqual(feature_turn([dict(low=1,high=2,pivot=1),dict(low=3,high=5,pivot=3),dict(low=1,high=4,pivot=5)],'up'),(3,True))
  p=[Pivot('bottom' if i%2==0 else 'top',v,i,str(i),str(i)) for i,v in enumerate([1,5,2,8,4,6,3,7])]
  r=segments(p);self.assertEqual(len(r),1);self.assertEqual(r[0]['end_pos'],3);self.assertEqual(r[0]['confirmed'],'6')

 def test_momentum(self):
  from chan_core_v330 import momentum_series
  x=[(str(i).zfill(3),100+i%9) for i in range(100)]
  self.assertEqual(momentum_series(x[:80]),{k:v for k,v in momentum_series(x).items() if k<'080'})
 def test_zone_lifecycle(self):
  from chan_core_v330 import movement_analysis,classify_zones
  prices=[10,20,12,18,14,25,22];p=[Pivot('bottom' if i%2==0 else 'top',v,i,str(i),str(i)) for i,v in enumerate(prices)]
  from chan_core_v330 import structures
  strokes=structures(p)['strokes'];r=movement_analysis(strokes)
  self.assertEqual(r['movement_events'][-1]['event'],'closed_up');self.assertEqual(r['movement_events'][-1]['confirmed'],'6')
  self.assertEqual(classify_zones(dict(low=1,high=2),dict(low=3,high=4)),'up_trend_proxy');self.assertEqual(r['divergences'],[])

 def test_divergence_positive_and_no_lookahead(self):
  from chan_core_v330 import movement_analysis
  # Explicit synthetic stroke fixture: entry up, then overlapping zone, weaker exit, retest.
  prices=[1,11,6,10,7,12,13,12.5]
  # The first pair cannot seed a zone: use explicit non-overlapping initial ranges.
  def stroke(a,b,i,duration=1):
   return dict(start=f'{i:02}',end=f'{i+1:02}',confirmed=f'{i+1:02}',low=min(a,b),high=max(a,b),direction='up' if b>a else 'down',amplitude=abs(b-a),duration=duration)
  # Seed after a completed first zone; second zone has a prior same-direction reference.
  values=[10,20,12,18,14,25,22,32,26,30,27,35,33]
  strokes=[stroke(a,b,i,10 if i==10 else 1) for i,(a,b) in enumerate(zip(values,values[1:]))]
  hist={f'{i:02}':1.0 for i in range(13)};hist['07']=5;hist['11']=0.1
  r=movement_analysis(strokes,hist)
  self.assertTrue(any(x['event']=='closed_up' for x in r['movement_events']))
  for n in range(1,len(strokes)+1):
   cutoff=strokes[n-1]['confirmed'];part=movement_analysis(strokes[:n],{k:v for k,v in hist.items() if k<=cutoff})
   for key in ('movement_events','divergences'):self.assertEqual(part[key],[x for x in r[key] if x['confirmed']<=cutoff])

 def test_six_trade_types_and_grouping(self):
  from chan_core_v330 import trade_points
  for side in ('B','S'):
   buy=side=='B'; direction='down' if buy else 'up';price=10 if buy else 20;pull=12 if buy else 18
   strokes=[dict(direction='up' if buy else 'down',low=10,high=20,end='01',confirmed='02'),dict(direction=direction,low=pull if buy else 10,high=20 if buy else pull,end='03',confirmed='04')]
   div=dict(kind='trend_divergence_proxy',direction=direction,stroke_index=0,time='00',confirmed='02',price=price,zone_id=1)
   z=dict(event='closed_up' if buy else 'closed_down',stroke_index=1,end='03',confirmed='04',retest_price=pull,zone_id=2)
   r=trade_points(strokes,dict(divergences=[div],movement_events=[z]));self.assertEqual([x['kind'] for x in r['trade_points']],[side+'1_candidate',side+'2_candidate',side+'3_candidate']);self.assertEqual(len(r['trade_groups']),2);self.assertEqual(len(r['trade_groups'][1]['types']),2)
   early=trade_points(strokes[:1],dict(divergences=[div],movement_events=[]));self.assertEqual(early['trade_points'],r['trade_points'][:1]);self.assertEqual(early['trade_groups'],r['trade_groups'][:1])
   strokes[1]['low' if buy else 'high']=price
   bad=trade_points(strokes,dict(divergences=[div],movement_events=[]));self.assertEqual(len(bad['trade_points']),1);self.assertEqual(len(bad['trade_audit']),1)
 def test_range_not_first(self):
  from chan_core_v330 import trade_points
  self.assertEqual(trade_points([{}],dict(divergences=[dict(kind='range_divergence_proxy')],movement_events=[]))['trade_points'],[])
