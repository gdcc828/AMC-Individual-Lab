"""Private acceptance record. No network access or repetition."""
import contextlib, csv, io, json, math, sys
from pathlib import Path
from guest import DIGEST
from verify import verify

def evaluate(path):
    results={}
    failures=[]
    def test(name, ok):
        results[name]=bool(ok)
        if not ok:
            failures.append(name)
    def data(name):
        return json.loads((path/(name+'.json')).read_text())
    details={}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            verify(path)
        e,u,a,v,s=map(data,['events','udp','analysis','verification','snmp'])
        test('SNMP',s['verdict']=='pass')
        details['snmp_issues']=s['issues']
        test('idle restored',e['idle_verified'])
        test('condition',e['condition']==e['condition_after'] and e['condition']['operational']['bandwidth']==125)
        test('source config',e['config']==e['config_after'] and len(e['config'].split()[0])==64)
        for key,x in v['cross_checks'].items():
            test(key,x)
        for r in ('tx','rx'):
            test(r+' executable',e[r+'_hash']==e[r+'_hash_after']==DIGEST)
            proc=v['process'][r]
            details[r+'_errors']=u[r]['errors']
            test(r+' native completion',proc and proc['native_complete'] and proc['elapsed']<=120
                 and proc['start']<proc['finish'] and not e[r+'_running'] and u[r]['final'])
        if not all(results[r+' native completion'] for r in ('tx','rx')):
            raise ValueError('native completion required')
        audit=data('audit')
        t=a['timing']
        start,end=t['start'],t['end']
        sockets={}
        for r in ('tx','rx'):
            events=[json.loads(line) for line in (path/(r+'.jsonl')).read_text().splitlines() if line.startswith('{')]
            meta=events[0]['data']
            spec=meta['test_start']
            test(r+' config',all(spec[k]==x for k,x in dict(protocol='UDP',target_bitrate=int(path.name)*1000,
                 blksize=300,duration=30,interval=3,num_streams=1,reverse=0,omit=0).items()))
            sockets[r],=meta['connected']
            iv=[o['data']['sum'] for o in events if o['event']=='interval']
            f=u[r]['final']
            z=audit[r]
            test(r+' intervals',z['max_gap']<=.00001 and abs(z['time_delta'])<=.5 and z['byte_delta']==0
                 and iv[0]['start']==0 and all(i['end']>i['start'] and i['bytes']%300==0 for i in iv))
            test(r+' timing uncertainty',z['alignment_s']+abs(e['wall_drift'])<=1 and abs(t['clock_drift'][r])<=.5)
            if r=='tx':
                test('sender rate',abs(f['bits_per_second']/(int(path.name)*1000)-1)<=.05)
                test('sender time',abs(f['seconds']-30)<=.5 and t['end_basis']=='native')
                test('sender intervals',len(iv)>=10 and all(abs(iv[i]['end']-3*(i+1))<=.5 for i in range(9)))
                test('sender datagrams',f['packets']*300==f['bytes']==sum(i['packets']*300 for i in iv))
            else:
                test('receiver datagrams',f['bytes']==300*(f['packets']-f['lost_packets']) and 0<=f['lost_packets']<=f['packets'])
        x,y=sockets['tx'],sockets['rx']
        test('flow',x['local_host']=='10.10.10.10' and x['remote_host']=='10.10.30.10' and x['remote_port']==5203
             and all(x[i+'_'+key]==y[j+'_'+key] for i,j in [('local','remote'),('remote','local')] for key in ('host','port')))
        test('events',12<=e['dial']<=e['confirmed']<=18 and abs(start-45)<=3 and abs(end-75)<=3
             and 192<=e['hangup_request']<=e['hung_up']<=198 and 177<=t['call_lower']<=t['call_upper']<=183)
        test('call timing bounds',max(e['confirmed']-e['dial'],e['hung_up']-e['hangup_request'])/2<=1)
        test('first media scrape',e['dial']<=audit['first_media']<=e['confirmed']+3)
        for key in ('rtp_baseline','rtp_tail'):
            frames=e[key]
            steps=sum((y[2]-x[2])%2**32==160 and (y[1]-x[1])%65536==1 for x,y in zip(frames,frames[1:]))
            details[key+'_20ms_steps']=steps
            test(key,len(frames)>=10 and steps>=8)
        test('RTP source',len(set(row[3] for row in e['rtp_baseline']+e['rtp_tail']))==1)
        with (path/'series.csv').open() as fh:
            rows=list(csv.DictReader(fh))
        def points(name,source,lo,hi):
            return sorted((float(r['t_s']),float(r['value'])) for r in rows if r['metric']==name
                and (source is None or r['source']==source) and lo<=float(r['t_s'])<hi and math.isfinite(float(r['value'])))
        idle=a['idle']
        test('idle',all(idle[k][3]==0 for k in ('calls','channels')) and all(idle[k][2]<5000 for k in ('out','in'))
             and not any(x>0 for m in ['pilot_rtp_rx_packets_per_second','pilot_udp_sender_bits_per_second','pilot_udp_receiver_bits_per_second']
                         for _,x in points(m,None,0,15)))
        b=a['base']
        n,low,p,high=b['pps']
        test('baseline',n>=5 and 45<=p<=55 and low>=.9*p and high<=1.1*p and b['jitter'][2]<=10 and
             b['gaps'][1]==b['gaps'][3] and all(70000<=b[k][2]<=105000 for k in ('in','out')))
        lo,hi=e['confirmed']+3,e['hangup_request']-3
        bounds=[0,e['dial'],start,end,195]
        counts={}
        for name,src in [('up','pilot-asterisk-ami'),('up','pilot-media-workload'),('up','pilot-snmp-exporter'),
                          ('pilot_udp_source_up','sender'),('pilot_udp_source_up','receiver'),('pilot_rtp_source_up',None),
                          ('asterisk_up',None),('asterisk_calls_active',None),('asterisk_channels',None),
                          ('pilot_rtp_rx_packets_per_second',None),('pilot_rtp_rx_jitter_ms',None)]:
            label=name+' '+(src or '')
            vals=points(name,src,0,195)
            if name.endswith('up'):
                test(label+' healthy',all(x==1 for _,x in vals))
            if name in ('asterisk_calls_active','asterisk_channels'):
                test(name+' stable',all(x==(2 if name=='asterisk_channels' else 1) for t0,x in vals if lo<=t0<hi))
            period=5 if src=='pilot-snmp-exporter' else 3
            metrics=[]
            for left,right in zip(bounds,bounds[1:]):
                if name.startswith('pilot_rtp_rx_'):
                    left,right=max(left,lo),min(right,hi)
                    if left>=right: continue
                times=[t0 for t0,x in vals if left<=t0<right]
                gap=max(y-x for x,y in zip([left]+times,times+[right]))
                metrics.append([len(times),round(gap,6)])
                test(label+' phase '+str(len(metrics)),len(times)==len(set(times)) and
                     len(times)>=.9*math.floor((right-left)/period) and gap<=2*period)
            counts[label.strip()]=metrics
        details['counts_and_max_gap_s']=counts
    except Exception as exc:
        failures.append(type(exc).__name__+' '+str(exc))
    verdict={'pass':not failures,'issues':failures,'checks':results,'details':details}
    (path/'qc.json').write_text(json.dumps(verdict,indent=2))
    print(path,'PASS' if not failures else failures,flush=True)
    if failures: raise SystemExit(1)

if __name__=='__main__':
    evaluate(Path(sys.argv[1]))
