"""Compare successful snapshots, never infer invalidation from absence."""
ACTIVE={'forming','waiting','confirmed','\u5f62\u6210\u4e2d','\u7b49\u5f85\u7a81\u7834','\u5df2\u786e\u8ba4'}
def key(r):
    return '|'.join(str(r.get(k,'')) for k in ('code','path','signal','buy_date'))
def compare(data,state):
    day=data['market_date']; old=state.get('seen',{}); sold=state.get('sells',{}); events=[]; first=not state.get('day'); same=state.get('day')==day
    if state.get('day','')>day: raise ValueError('older snapshot')
    seen=dict(old); sells=dict(sold); valid={s['code'] for s in data['stocks']}; rows=[r for r in data['rows'] if r['code'] in valid]
    for r in rows:
        k=key(r); p=old.get(k); status=r['status']; below=r.get('current')=='below_boundary'; current=dict(status=status,below=below,confirm=r.get('confirm_time'),trigger=r.get('trigger'),day=day)
        kinds=[]
        if not first:
            if p is None and status in ACTIVE and not below:kinds.append('new_candidate')
            if p and p['status']!=status:kinds.append('status_changed')
            if current['confirm'] and (not p or p.get('confirm')!=current['confirm']):kinds.append('new_confirmation')
            if p and not p['below'] and below:kinds.append('boundary_crossed')
            if p and current['trigger'] is not None and p.get('trigger')!=current['trigger']:kinds.append('trigger_changed')
        for kind in kinds:events.append(dict(id=k+'|'+kind+'|'+day+'|'+str(status)+'|'+str(current['trigger']),day=day,code=r['code'],name=r['name'],kind=kind,path=r['path'],signal=r['signal'],status=status))
        seen[k]=current
    for s in data['stocks']:
        c=s['code']; now=set(s.get('sell',[])); prior=set(sold.get(c,[]))
        if not first and c in sold:
            for v in sorted(now-prior):events.append(dict(id=c+'|'+v+'|'+day,day=day,code=c,name=s['name'],kind='new_sell',signal=v))
        sells[c]=sorted(now)
    history={e['id']:e for e in state.get('events',[])}
    for e in events:history[e['id']]=e
    # Keep all observed keys so disappearance and reappearance do not create false new alerts.
    result=dict(day=day,seen=seen,sells=sells,events=sorted(history.values(),key=lambda e:e['day'],reverse=True)[:2000],baseline_day=state.get('baseline_day',day))
    return result
