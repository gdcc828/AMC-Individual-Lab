"""Deterministic RC1 serialization. Positive allowlist, no free text from logs."""
import csv, io, json, math
from pathlib import Path
IDS={'20':'K7D','60':'Q2F','100':'B9N'}
SOURCE={'R1-IOL':'RA','R2-IOL':'RC','pilot-asterisk-ami':'PBX','pilot-media-workload':'C',
        'pilot-snmp-exporter':'collector','sender':'TX','receiver':'RX'}
METRIC={'asterisk_calls_active':'calls','asterisk_channels':'up_channels','asterisk_up':'source_up',
        'up':'scrape_up','pilot_rtp_source_up':'source_up','pilot_udp_source_up':'source_up',
        'pilot_wan_ingress_bits_per_second':'wan_in_bps','pilot_wan_egress_bits_per_second':'wan_out_bps',
        'ifInDiscards':'in_discards_pkts','ifOutDiscards':'out_discards_pkts',
        'pilot_rtp_rx_packets_per_second':'rtp_pps','pilot_rtp_rx_jitter_ms':'rtp_jitter_ms',
        'pilot_rtp_rx_sequence_gaps':'gaps_pkts','pilot_rtp_rx_reordered_packets':'reordered_pkts',
        'pilot_rtcp_rx_jitter_ms':'rtcp_jitter_ms','pilot_rtcp_rx_loss_percent':'rtcp_loss_pct',
        'pilot_rtcp_rx_cumulative_lost_packets':'rtcp_lost_pkts'}
HEADERS={'events':'t_s,event,error_s','series':'t_s,source,metric,value',
         'intervals':'role,start_s,end_s,bytes,bps',
         'totals':'role,start_s,duration_s,bytes,bps,datagrams,lost_datagrams,loss_pct,jitter_ms',
         'gaps':'source,metric,start_s,end_s,reason'}
DEFS={
'time':'Seconds relative to record start. Measured event observations or estimates with error_s bounds. Answer and hangup are command/confirmation midpoints. First RTP is the first rate scrape, not a packet timestamp. UDP starts use guest epoch bin midpoints corrected for clock offset. Data ends add native duration. RX summary observation is a scrape. Intervals are half-open.',
'units':'Decimal SI, bps = bits/s, pps = packets/s, B = bytes, ms = milliseconds, pct = percent. Empty or null means unavailable.',
'health':'scrape_up = target reached, source_up = underlying source available (1 yes, 0 no). Samples every 3 s except collector self-check every 5 s. PBX calls and up_channels are active call and up channel counts.',
'WAN':'RA Et0/1 out before link, RC Et0/0 in after link. Reverse RA in and RC out. wan_in_bps and wan_out_bps are 8 times the rate of interface octet counters over the trailing 15 s, evaluated every 3 s, including overhead and other traffic. in_discards_pkts and out_discards_pkts are cumulative interface counters every 3 s.',
'RTP':'Forward at C, 3 s scrapes, expires after 3 s inactivity. rtp_pps = (arrivals including duplicates minus one)/elapsed over up to 3 s ending at latest arrival. rtp_jitter_ms = smoothed absolute transit variation, gain 1/16 at 8 kHz. gaps_pkts and reordered_pkts are cumulative capture observations with a 64-packet horizon, subject to reset on stream change, large jump or inactivity.',
'RTCP':'Matching receiver report block, sampled every 3 s, held up to 12 s. rtcp_jitter_ms = ticks/8, rtcp_loss_pct = 100 times report-interval fraction/256, rtcp_lost_pkts = signed cumulative loss. Repeated samples may reflect a single report.',
'UDP':'TX and RX native payload intervals (nominal 3 s including any partial tail) and role-specific final summaries. TX datagrams N = sent count. RX datagrams H = highest sequence included. RX lost_datagrams L = reported gaps through H. RX loss_pct uses H. RX jitter_ms is native UDP jitter. R = RX bytes divided by datagram_B. T = N minus H counts terminal positions outside the RX gap counter. Their disposition is unknown.',
'gaps':'Expected missing slots use derived times, with equal start and end for a point. Intervals with missing input counters are flagged. No imputed samples.'}
LIMITS=['Clocks and scrape cadence limit temporal precision. First observations can follow events.',
        'Interface counters do not isolate a queue. Only the forward RTP leg is sampled. No playout or synchronized one-way delay measurement.',
        'UDP application logs cannot independently identify duplicates, late arrivals or packet disposition on the wire. UDP and voice statistics refer to distinct streams.']
def raw(path,key):
    return json.loads((path/(key+'.json')).read_text())

def render(path):
    if not raw(path,'decision')['pass']: raise ValueError('record on hold')
    e,u,a,s=[raw(path,k) for k in ('events','udp','audit','snmp')]
    bounds={r:a[r]['alignment_s']+abs(e['wall_drift']) for r in ['tx','rx']}
    context=dict(id=IDS[path.name],duration_s=195,path='A (caller and PBX) to RA to conditioned WAN to RC to C (receiver)',
        direction='Forward RTP and UDP from A to C, return RTCP from C. Separate management.',
        codec='PCMU, PT0 at 8 kHz, verified using RTP headers and timestamp increments',
        packetization_ms=20,capacity_kbps=e['condition']['operational']['bandwidth'],
        capacity_readback='Enabled operational link setting measured before and after the record, not achieved throughput.',
        datagram_B=300,clock_error_s=max(bounds.values()),definitions=DEFS,limitations=LIMITS)
    def bracket(k,l,event):
        return [(e[k]+e[l])/2,event,(e[l]-e[k])/2]
    events=[bracket('dial','confirmed','answer'),[a['first_media'],'first_rtp_scrape',0],
            bracket('hangup_request','hung_up','hangup')]
    totals=[]
    for role in ['tx','rx']:
        start=u[role]['epoch_mid_s']
        f=u[role]['final']
        events.extend([[start,role+'_start',bounds[role]],[start+f['seconds'],role+'_data_end',bounds[role]]])
        totals.append([role.upper(),start,f['seconds'],f['bytes'],f['bits_per_second'],f['packets']]+
                      ([f['lost_packets'],f['lost_percent'],f['jitter_ms']] if role=='rx' else [None]*3))
    if a['first_rx_final'] is not None:
        events.append([a['first_rx_final'],'rx_summary_scrape',0])
    series=[]
    gaps=[]
    present={}
    with (path/'series.csv').open() as fh:
        for row in csv.DictReader(fh):
            t=float(row['t_s'])
            if not (0<=t<195 and row['metric'] in METRIC):continue
            src=SOURCE[row['source']]
            key=METRIC[row['metric']]
            if not math.isfinite(float(row['value'])):continue
            slot=present.setdefault((src,key),set())
            if t in slot: raise ValueError('duplicate metric')
            slot.add(t)
            series.append([t,src,key,row['value']])
    def gap(src,metric,start,end,reason):
        gaps.append((src,metric,start,end,reason))
    for item in s['missing']:
        src,key=item['stream'].split()
        metric={**METRIC,'ifHCInOctets':'in_octets','ifHCOutOctets':'out_octets'}[key]
        t=item['expected_s']
        gap(SOURCE[src],metric,t,t,item['reason'])
    for src,times in s['affected_rates'].items():
        for t in times:
            gap(SOURCE[src],'wan_out_bps' if src=='R1-IOL' else 'wan_in_bps',t-15,t,'missing input in trailing window')
    for src in ('RA','RC','PBX','C','TX','RX','collector'):
        health='source_up' if src in ('TX','RX') else 'scrape_up'
        obs=sorted(present[src,health])
        step=5 if src=='collector' else 3
        if src not in ('RA','RC'):
            for i in range(195//step):
                t=round(obs[0]%step+i*step,6)
                if not any(abs(x-t)<=.25 for x in obs):gap(src,health,t,t,'absent expected slot')
        items={'PBX':['calls','up_channels','source_up'],'C':['source_up','rtp_pps','rtp_jitter_ms','gaps_pkts',
             'reordered_pkts','rtcp_jitter_ms','rtcp_loss_pct','rtcp_lost_pkts']}.get(src,[])
        if src in ('RA','RC'):items=['in_discards_pkts','out_discards_pkts','wan_in_bps' if src=='RA' else 'wan_out_bps']
        for key in items:
            active=src=='C' and key!='source_up'
            lo,hi=(e['confirmed']+3,e['hangup_request']-3) if active else (0,195)
            times=present.get((src,key),set())
            if not times:
                gap(src,key,lo,hi,'unavailable series')
                continue
            grid=present[src,'wan_out_bps' if src=='RA' else 'wan_in_bps'] if key.startswith('wan_') else obs
            for t in sorted(grid):
                if lo<=t<hi and t not in times:gap(src,key,t,t,'unavailable at observation')
    with (path/'intervals.csv').open() as fh:
        intervals=[[r['role'].upper(),r['start_s'],r['end_s'],r['bytes'],r['bps']] for r in csv.DictReader(fh)]
    tables=dict(events=sorted(events),series=sorted(series),intervals=intervals,totals=totals,gaps=sorted(set(gaps)))
    out=io.StringIO()
    out.write('context\n'+json.dumps(context,separators=(',',':'),allow_nan=False)+'\n')
    for key,header in HEADERS.items():
        out.write(key+'\n'+header+'\n')
        csv.writer(out,lineterminator='\n').writerows(tables[key])
    return out.getvalue().encode()
