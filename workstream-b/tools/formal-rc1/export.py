"""Controller pilot tables only. Times are seconds relative to the local start."""
import csv,json,sys
from pathlib import Path

def export(path):
    info=json.loads((path/'events.json').read_text())
    t=info['origin']
    with (path/'series.csv').open('w') as f:
        out=csv.writer(f)
        out.writerow(['t_s','metric','source','value'])
        for r in json.loads((path/'prom.json').read_text()):
            m=r['metric']
            if m['__name__']=='asterisk_channels' and m.get('state')!='up':
                continue
            src=m.get('router') or m.get('role') or m.get('job','collector')
            for x,v in r['values']:
                out.writerow([round(x-t,6),m['__name__'],src,v])
    summary={}
    with (path/'intervals.csv').open('w') as f:
        out=csv.writer(f)
        out.writerow(['role','start_s','end_s','bytes','bps'])
        for role in ['tx','rx']:
            data=[json.loads(line) for line in (path/(role+'.jsonl')).read_text().splitlines() if line.startswith('{')]
            start=next(d['data'] for d in data if d['event']=='start')
            # iperf epoch seconds are truncated. Use bin midpoint and retain uncertainty.
            base=start['timestamp']['timesecs']+.5-t-info[role+'_before']['offset']
            final=None
            for event in data:
                if event['event']=='interval':
                    s=event['data']['sum']
                    out.writerow([role,base+s['start'],base+s['end'],s['bytes'],s['bits_per_second']])
                if event['event']=='end':
                    final=event['data'].get('sum_sent' if role=='tx' else 'sum_received')
            errors=[d['data'] for d in data if d['event']=='error']
            summary[role]=dict(epoch_mid_s=base,final=final,errors=errors,
                               clean_end=bool(final and not errors))
    (path/'udp.json').write_text(json.dumps(summary,indent=2))

if __name__=='__main__':
    export(Path(sys.argv[1]))
