"""Recompute descriptive pilot statistics from the archived exports."""
from pathlib import Path
from statistics import median
import csv, json, math, sys

def analyze(path):
    events=json.loads((path/'events.json').read_text())
    udp=json.loads((path/'udp.json').read_text())
    rows=list(csv.DictReader((path/'series.csv').open()))
    def samples(metric,src=''):
        return sorted((float(r['t_s']),float(r['value'])) for r in rows if r['metric']==metric and (not src or r['source']==src))
    def window(series,a,b):
        return [(t,x) for t,x in series if a<=t<b and math.isfinite(x)]
    start=udp['tx']['epoch_mid_s']
    native=udp['tx']['final']
    target=json.loads((path/'tx.jsonl').read_text().splitlines()[0])['data']['test_start']['duration']
    end=start+(native['seconds'] if native else target)
    stop=events['hangup_request']
    fields={'pps':('pilot_rtp_rx_packets_per_second',),'jitter':('pilot_rtp_rx_jitter_ms',),
            'gaps':('pilot_rtp_rx_sequence_gaps',),'reordered':('pilot_rtp_rx_reordered_packets',),
            'rtcp_ms':('pilot_rtcp_rx_jitter_ms',),'loss_pct':('pilot_rtcp_rx_loss_percent',),
            'lost':('pilot_rtcp_rx_cumulative_lost_packets',),
            'out':('pilot_wan_egress_bits_per_second','R1-IOL'),
            'in':('pilot_wan_ingress_bits_per_second','R2-IOL'),
            'calls':('asterisk_calls_active',),'channels':('asterisk_channels',)}
    series={k:samples(*v) for k,v in fields.items()}
    phases={'idle':(0,15),'base':(start-18,start),'load':(start,end),'late':(start+15,end),
            'early':(end,end+30),'last':(stop-30,stop)}
    result={}
    for name,(a,b) in phases.items():
        stats={}
        for k,v in series.items():
            xs=[x for _,x in window(v,a,b)]
            if xs:
                stats[k]=[len(xs),min(xs),median(xs),max(xs)]
        result[name]=stats
    baseline=result['base']
    p,j=baseline['pps'][2],baseline['jitter'][2]
    band=[]
    for t,x in window(series['pps'],end,stop):
        near=[y for u,y in series['jitter'] if abs(u-t)<.1]
        band.append((t,bool(near and .9*p<=x<=1.1*p and near[0]<=j+5)))
    suffix=[]
    for t,ok in reversed(band):
        if not ok or (suffix and suffix[-1]-t>4):
            break
        suffix.append(t)
    coverage={}
    for metric,src in sorted(set((r['metric'],r['source']) for r in rows)):
        v=samples(metric,src)
        a,b=(events['confirmed']+3,stop-3) if metric.startswith(('asterisk_calls','asterisk_channels','pilot_rt')) else (0,195)
        vals=window(v,a,b)
        if vals:
            times=[a]+[t for t,x in vals]+[b]
            coverage[metric+' '+src]=[len(vals),round(max(y-x for x,y in zip(times,times[1:])),3),
                                      min(x for t,x in vals),max(x for t,x in vals)]
    result['coverage']=coverage
    result['timing']=dict(end_basis='native' if native else 'configured duration only',start=start,end=end,stable_suffix_start=min(suffix,default=None),
        tail_in_band=sum(ok for t,ok in band if t>=stop-30),
        call_lower=stop-events['confirmed'],call_upper=events['hung_up']-events['dial'],
        clock_drift={r:events[r+'_after']['offset']-events[r+'_before']['offset'] for r in ('tx','rx')})
    (path/'analysis.json').write_text(json.dumps(result,indent=2))
    print(path,result['timing'])
    for k in phases:
        print(k,' '.join(f'{f}={s[2]:.3f}({s[0]})' for f,s in result[k].items()))

if __name__=='__main__':
    for p in sys.argv[1:]:
        analyze(Path(p))
