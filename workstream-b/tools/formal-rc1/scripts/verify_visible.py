"""Reconstruct expected samples directly from Prometheus range vectors and native logs."""
import sys,json,math
from pathlib import Path
from readback import scan,index,sha
def verify(d,blob):
    record=scan(blob)
    series=index(record)
    e=json.loads((d/'events.json').read_text())
    ctx=record['context']
    assert ctx['duration_s']==195 and ctx['packetization_ms']==20 and ctx['datagram_B']==300
    assert ctx['capacity_kbps']==e['condition']['operational']['bandwidth']==125
    mapping={
     'RA':['wan_in_bps','wan_out_bps','in_discards_pkts','out_discards_pkts','scrape_up'],
     'RC':['wan_in_bps','wan_out_bps','in_discards_pkts','out_discards_pkts','scrape_up'],
     'C':['source_up','scrape_up','rtp_pps','rtp_jitter_ms','gaps_pkts','reordered_pkts','rtcp_jitter_ms','rtcp_loss_pct','rtcp_lost_pkts'],
     'PBX':['calls','up_channels','source_up','scrape_up'],'TX':['source_up'],'RX':['source_up'],'collector':['scrape_up']}
    lookup={'calls':'asterisk_calls_active','up_channels':'asterisk_channels','scrape_up':'up',
          'in_discards_pkts':'ifInDiscards','out_discards_pkts':'ifOutDiscards',
          'wan_in_bps':'pilot_wan_ingress_bits_per_second','wan_out_bps':'pilot_wan_egress_bits_per_second',
          'rtp_pps':'pilot_rtp_rx_packets_per_second','rtp_jitter_ms':'pilot_rtp_rx_jitter_ms',
          'gaps_pkts':'pilot_rtp_rx_sequence_gaps','reordered_pkts':'pilot_rtp_rx_reordered_packets',
          'rtcp_jitter_ms':'pilot_rtcp_rx_jitter_ms','rtcp_loss_pct':'pilot_rtcp_rx_loss_percent',
          'rtcp_lost_pkts':'pilot_rtcp_rx_cumulative_lost_packets'}
    expected=set()
    raw=json.loads((d/'prom.json').read_text())
    for source,names in mapping.items():
        field,identifier={'RA':('router','R1-IOL'),'RC':('router','R2-IOL'),'TX':('role','sender'),
            'RX':('role','receiver'),'C':('job','pilot-media-workload'),'PBX':('job','pilot-asterisk-ami'),
            'collector':('job','pilot-snmp-exporter')}[source]
        for name in names:
            key=lookup.get(name,{'PBX':'asterisk_up','C':'pilot_rtp_source_up'}.get(source,'pilot_udp_source_up'))
            matches=[r for r in raw if r['metric']['__name__']==key and r['metric'].get(field)==identifier
                     and (name!='up_channels' or r['metric'].get('state')=='up')]
            assert len(matches)<=1,(source,name,len(matches))
            samples=[(round(t-e['origin'],6),float(v)) for r in matches for t,v in r['values']
                     if 0<=t-e['origin']<195 and math.isfinite(float(v))]
            assert samples==series.get((source,name),[]),(source,name,len(samples))
            if samples:expected.add((source,name))
    assert set(series)==expected
    events={v['event']:float(v['t_s']) for v in record['events']}
    assert len(record['events'])==len(events)
    assert e['dial']<=events['answer']<=e['confirmed'] and e['hangup_request']<=events['hangup']<=e['hung_up']
    assert events['first_rtp_scrape']==series['C','rtp_pps'][0][0]
    assert len(record['totals'])==2
    for role in ['TX','RX']:
        tag=role.lower()
        log=[json.loads(line)['data'] for line in (d/(tag+'.jsonl')).read_text().splitlines()]
        t0=log[0]['timestamp']['timesecs']+.5-e['origin']-e[tag+'_before']['offset']
        assert events[tag+'_start']==t0
        iv=[r for r in record['intervals'] if r['role']==role]
        assert len(iv)==len(log)-2
        for obs,orig in zip(iv,log[1:-1]):
            s=orig['sum']
            assert int(obs['bytes'])==s['bytes'] and float(obs['bps'])==s['bits_per_second']
            assert float(obs['start_s'])==t0+s['start'] and float(obs['end_s'])==t0+s['end']
        f=log[-1]['sum_sent' if role=='TX' else 'sum_received']
        row,=[r for r in record['totals'] if r['role']==role]
        assert float(row['start_s'])==t0 and events[tag+'_data_end']==t0+f['seconds']
        for k,m in [('duration_s','seconds'),('bytes','bytes'),('bps','bits_per_second'),('datagrams','packets')]:
            assert float(row[k])==f[m]
        for k,m in [('loss_pct','lost_percent'),('lost_datagrams','lost_packets'),('jitter_ms','jitter_ms')]:
            assert (float(row[k])==f[m] if role=='RX' else row[k]=='')
    return dict(id=ctx['id'],sha256=sha(blob),bytes=len(blob),samples=len(record['series']),
        streams=len(series),intervals=len(record['intervals']),gaps=len(record['gaps']),
        parity='range vectors, native intervals, final summaries and event brackets verified',leakage_scan='passed')
