"""Recompute the revised pilot results without contacting a lab."""
import csv,json,sys
from pathlib import Path
from export import export
from analyze import analyze
from audit import audit
from completeness import check

def verify(p):
    def get(file):
        return json.loads((p/(file+'.json')).read_text())
    export(p)
    analyze(p)
    check(p)
    e,u,a=get('events'),get('udp'),get('analysis')
    s=get('snmp')
    if u['rx']['final']:
        audit(p)
    times=a['timing']
    proc={}
    for role in ['tx','rx']:
        item=e[role+'_process']
        before=e[role+'_before']
        after=e[role+'_after']
        if not item:
            proc[role]=None
            continue
        base=e['origin']+before['offset']
        proc[role]=dict(item,start_s=item['start']-base,finish_s=item['finish']-base,
             finish_minus_data_end_s=item['finish']-base-u[role]['epoch_mid_s']-u[role]['final']['seconds'] if u[role]['final'] else None,
             native_complete=bool(u[role]['clean_end'] and item['code']==0 and not item['timeout'] and item['limit']==120))
    logs={}
    for role in ['tx','rx']:
        logs[role]=[json.loads(line) for line in (p/(role+'.jsonl')).read_text().splitlines() if line.startswith('{')]
    ends={r:[event['data'] for event in stream if event['event']=='end'] for r,stream in logs.items()}
    paired=dict(same_connection=bool(logs['tx'][0]['data'].get('cookie')) and
             logs['tx'][0]['data'].get('cookie')==logs['rx'][0]['data'].get('cookie'))
    # Server sum_sent is a zero placeholder even in clean runs. Compare sender
    # native bytes against its own intervals, and each side's receiver totals.
    for field in ('sum_received',):
        paired[field]=len(ends['tx'])==len(ends['rx'])==1 and all(
            ends['tx'][0].get(field,{}).get(k) is not None and
            ends['tx'][0][field][k]==ends['rx'][0].get(field,{}).get(k)
            for k in ('packets','bytes','lost_packets'))
    if ends['tx'] and ends['rx']:
        tx=ends['tx'][0].get('sum_sent') or {}
        rx=ends['rx'][0].get('sum_received') or {}
        paired['interval_tx_bytes']=tx.get('bytes')==sum(d['data']['sum']['bytes'] for d in logs['tx'] if d['event']=='interval')
        paired['interval_rx_bytes']=rx.get('bytes')==sum(d['data']['sum']['bytes'] for d in logs['rx'] if d['event']=='interval')
        paired['datagram_balance']=bool(tx and rx and tx['packets']==rx['packets'] and
                tx['bytes']==rx['bytes']+300*rx['lost_packets'])
    with (p/'series.csv').open() as f:
        rows=list(csv.DictReader(f))
    def points(name,src=None):
        return sorted((float(r['t_s']),float(r['value'])) for r in rows if r['metric']==name and (src is None or r['source']==src))
    gaps=[]
    # AMI and media use separate targets. Use their actual scrape times as expected instants.
    coverage={}
    for job,metrics in [('pilot-asterisk-ami',['asterisk_up','asterisk_calls_active','asterisk_channels']),
            ('pilot-media-workload',['pilot_rtp_source_up','pilot_rtp_rx_packets_per_second','pilot_rtp_rx_jitter_ms',
              'pilot_rtcp_rx_loss_percent','pilot_rtcp_rx_cumulative_lost_packets','pilot_rtcp_rx_jitter_ms',
              'pilot_rtp_rx_sequence_gaps','pilot_rtp_rx_reordered_packets'])]:
        grid=points('up',job)
        for t,x in grid:
            if 0<=t<195 and x!=1:
                gaps.append([job,t,'scrape failed'])
        for (t,_),(v,_) in zip(grid,grid[1:]):
            if v-t>3.25 and 0<v and t<195:
                gaps.append([job,[t,v],'scrape gap'])
        for name in metrics:
            active='_rx_' in name
            lo,hi=(e['confirmed']+3,192) if active else (0,195)
            expected={t for t,x in grid if lo<=t<hi}
            obs={t for t,x in points(name) if lo<=t<hi}
            coverage[name]=[len(obs),len(expected)]
            for t in sorted(expected-obs):
                gaps.append([name,t,'unavailable at scrape'])
    tail=lambda m:[x for t,x in points(m) if 165<=t<195]
    counts=tail('pilot_rtcp_rx_cumulative_lost_packets')
    good=times['tail_in_band']
    n=len(tail('pilot_rtp_rx_packets_per_second'))
    suffix=times['stable_suffix_start']
    verdict=dict(cross_checks=paired,process=proc,snmp=s['verdict'],coverage=coverage,gaps=gaps,tail=[good,n],
        stable_s=195-suffix if suffix is not None else None,rtcp_final_range=[min(counts),max(counts)] if counts else None)
    missing={'snmp':s['missing'],'ami_media':gaps,'udp':[]}
    for role in ['tx','rx']:
        if not u[role]['final']:
            iv=[o['data']['sum'] for o in logs[role] if o['event']=='interval']
            missing['udp'].append(dict(role=role,native_end_summary=None,actual_data_end_s=None,
                observed_through_role_s=iv[-1]['end'] if iv else None,
                full_duration_s=None,full_rate_bps=None,reason=u[role]['errors']))
        elif not u[role]['clean_end']:
            missing['udp'].append(dict(role=role,clean_completion=False,summary_status='provisional',reason=u[role]['errors']))
    (p/'missing.json').write_text(json.dumps(missing,indent=2))
    (p/'verification.json').write_text(json.dumps(verdict,indent=2))
    print(verdict)
if __name__=='__main__':
    for name in sys.argv[1:]:
        verify(Path(name))
