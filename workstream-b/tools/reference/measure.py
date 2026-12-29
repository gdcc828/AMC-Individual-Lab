"""Private reference calculations from visible evidence only."""
from statistics import median
from readback import decode,index,sha
import json

def runs(points,condition):
    blocks=[]
    last=None
    for row in points:
        if condition(*row):
            if last is None or not 2<=row[0]-last<=4:
                blocks.append([])
            blocks[-1].append(row[0])
            last=row[0]
        else:
            last=None
    return [[b[0],b[-1],len(b)] for b in blocks if len(b)>=3]

def describe(blob):
    d=decode(blob)
    src=index(d)
    events={r['event']:float(r['t_s']) for r in d['events']}
    s,e=events['tx_start'],events['tx_data_end']
    windows={'idle':[0,15],'baseline':[s-18,s],'sending':[s,e],'last_sending_15':[e-15,e],
             'early_recovery':[e,e+30],'last_30':[165,195],'last_15':[180,195]}
    stats={}
    for phase,(a,b) in windows.items():
        stats[phase]={}
        for (source,m),values in src.items():
            subset=[(t,x) for t,x in values if a<=t<b]
            samples=[x for t,x in subset]
            stats[phase][source+'.'+m]=dict(n=len(samples),median=median(samples) if samples else None,
                minimum=min(samples,default=None),maximum=max(samples,default=None),
                times=[t for t,x in subset])
    def med(k):
        return stats['baseline'][k]['median']
    rate=med('C.rtp_pps')
    jit=med('C.rtp_jitter_ms')
    def c(m):
        return dict(src.get(('C',m),[]))
    p,j,l,f=[c(m) for m in ['rtp_pps','rtp_jitter_ms','rtcp_lost_pkts','rtcp_loss_pct']]
    media=[(t,p[t],j[t]) for t in sorted(p.keys()&j.keys()) if t>=s]
    def normal(t,v,z):
        return .9*rate<=v<=1.1*rate and z<=jit+5
    low=runs(media,lambda t,v,z:v<.9*rate)
    high=runs(media,lambda t,v,z:z>jit+5)
    normal_runs=runs(media,normal)
    overshoot=[(t,v) for t,v,z in media if v>1.1*rate]
    repair=[]
    for onset in sorted(set(r[0] for r in low+high)):
        if repair and (repair[-1]['return_s'] is None or onset<=repair[-1]['return_s']):continue
        restored=next((x for x,y,n in normal_runs if x>onset),None)
        repair.append(dict(onset_s=onset,previous_s=max((t for t in p if t<onset),default=None),return_s=restored,
            duration_s=restored-onset if restored is not None else None))
    suffix=[]
    for row in reversed(media):
        if row[0]<e or not normal(*row) or (suffix and suffix[-1]-row[0]>4):break
        suffix.append(row[0])
    def tail(seconds):
        rows=[r for r in media if r[0]>=195-seconds]
        times=[195-seconds]+[r[0] for r in rows]+[195]
        lost=[v for t,v in l.items() if t>=195-seconds]
        return dict(n=len(rows),in_band=sum(normal(*r) for r in rows),max_gap=max(y-x for x,y in zip(times,times[1:])),
            cumulative_range=[min(lost),max(lost)] if lost else None,
            peak_fraction=max((v for t,v in f.items() if t>=195-seconds),default=None))
    changes=[]
    prev=None
    for t,loss in sorted(l.items()):
        if prev is not None and loss!=prev:
            changes.append([t,prev,loss,f.get(t)])
        prev=loss
    left=src['RA','wan_out_bps']
    right=dict(src['RC','wan_in_bps'])
    pairs=[]
    for t,v in left:
        u=min(right,key=lambda x:(abs(x-t),x),default=None)
        if u is not None and abs(u-t)<=2:
            pairs.append([(t+u)/2,v,right.pop(u),t,u])
    # Match on evaluation time, require both sources to be within the phase.
    available=[r for r in pairs if min(r[3:])>=s]
    load=[r for r in available if max(r[3:])<e]
    after=[r for r in available if min(r[3:])>=e+15]
    near=runs(available,lambda t,a,b,x,y:b>=112500)
    mismatch=runs(available,lambda t,a,b,x,y:abs(a-b)>=10000)
    pressure=runs(load,lambda t,a,b,x,y:b>=112500 and a-b>=10000)
    excess=runs(after,lambda t,a,b,x,y:b>=med('RC.wan_in_bps')+10000 and abs(a-med('RA.wan_out_bps'))<=.1*med('RA.wan_out_bps'))
    discards={source+'.'+k:vals[-1][1]-vals[0][1] for (source,k),vals in src.items() if 'discards' in k}
    return dict(id=d['context']['id'],input_sha256=sha(blob),events=d['events'],udp=d['totals'],windows=windows,stats=stats,
        missing=d['gaps'],thresholds=dict(low_pps=.9*rate,high_pps=1.1*rate,high_jitter_ms=jit+5),
        low_runs=low,jitter_runs=high,overshoot=overshoot,episodes=repair,sustained_normal=normal_runs,
        stable_suffix_s=min(suffix,default=None),delay_to_suffix_s=min(suffix)-e if suffix else None,
        final15=tail(15),final30=tail(30),loss_changes=changes,peak_fraction=max(f.values(),default=None),
        peak_gaps=max(c('gaps_pkts').values(),default=None),discard_deltas=discards,
        paired_wan=pairs,near_capacity=near,mismatch=mismatch,pressure=pressure,excess_after_smoothing=excess)
