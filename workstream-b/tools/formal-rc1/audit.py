"""Private completeness, timing and delivery diagnostics for the three pilots."""
import csv,json,sys
from pathlib import Path
from statistics import median

def audit(p):
    def read(name):
        return json.loads((p/(name+'.json')).read_text())
    e,u,a=map(read,['events','udp','analysis'])
    rows=list(csv.DictReader((p/'series.csv').open()))
    intervals=list(csv.DictReader((p/'intervals.csv').open()))
    start,end=a['timing']['start'],a['timing']['end']
    def points(name,lo=0,hi=195,src=None):
        return sorted((float(r['t_s']),float(r['value'])) for r in rows if r['metric']==name
                      and (not src or r['source']==src) and lo<=float(r['t_s'])<hi)
    checks={}
    for role in ['tx','rx']:
        f=u[role]['final']
        iv=[r for r in intervals if r['role']==role]
        before,after=e[role+'_before'],e[role+'_after']
        if not f:
            seconds=float(iv[-1]['end_s'])-float(iv[0]['start_s'])
            checks[role]=dict(duration=None,intervals=len(iv),observed_s=seconds,
                observed_kbps=sum(int(r['bytes']) for r in iv)*.008/seconds,
                alignment_s=.5+max(before['error'],after['error'])+abs(before['offset']-after['offset']))
            continue
        checks[role]=dict(duration=f['seconds'],kbps=f['bits_per_second']/1000,
              packets=f['packets'],intervals=len(iv),byte_delta=sum(int(r['bytes']) for r in iv)-f['bytes'],
              time_delta=float(iv[-1]['end_s'])-float(iv[0]['start_s'])-f['seconds'],
              max_gap=max(abs(float(y['start_s'])-float(x['end_s'])) for x,y in zip(iv,iv[1:])),
              alignment_s=.5+max(before['error'],after['error'])+abs(before['offset']-after['offset']))
    test=json.loads((p/'tx.jsonl').read_text().splitlines()[0])['data']['test_start']
    assert test['target_bitrate']==int(p.name)*1000 and test['blksize']==300 and test['duration']==30
    assert e['idle_verified'] and not e['rx_running'] and not e['tx_running'] and e['condition_after']==e['condition']
    checks['down']=[(r['source'],float(r['t_s'])) for r in rows if (r['metric']=='up' or r['metric'].endswith('_up')) and float(r['value'])!=1 and 0<=float(r['t_s'])<195]
    checks['loss']=u['rx']['final']['lost_packets']
    checks['first_media']=points('pilot_rtp_rx_packets_per_second')[0][0]
    checks['first_rx_final']=next((t for t,x in points('pilot_udp_final_packets',start) if x==u['rx']['final']['packets']),None)
    checks['discards']={k:v[3]-v[2] for k,v in a['coverage'].items() if 'Discards' in k}
    for metric in ('pilot_rtp_rx_packets_per_second','pilot_rtp_rx_jitter_ms','pilot_rtcp_rx_loss_percent','pilot_rtcp_rx_cumulative_lost_packets','pilot_rtp_rx_sequence_gaps','pilot_rtcp_rx_jitter_ms'):
        vals=[x for _,x in points(metric,start)]
        checks[metric]=[min(vals),max(vals)]
    for key,metric,src in [('out','pilot_wan_egress_bits_per_second','R1-IOL'),('in','pilot_wan_ingress_bits_per_second','R2-IOL')]:
        v=points(metric,end+15,195,src)
        checks[key+'_last_above']=max((t for t,x in v if x>a['base'][key][2]*1.1),default=None)
    checks['rtp_low_times']=[t for t,x in points('pilot_rtp_rx_packets_per_second',start) if x<.9*a['base']['pps'][2]]
    checks['jitter_high_times']=[t for t,x in points('pilot_rtp_rx_jitter_ms',start) if x>a['base']['jitter'][2]+5]
    (p/'audit.json').write_text(json.dumps(checks,indent=2))
    print(p,checks)

if __name__=='__main__':
    for p in sys.argv[1:]:
        audit(Path(p))
