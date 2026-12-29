"""Independent recomputation from raw controller logs and public CSV, without the reference modules."""
import csv, json, statistics, hashlib, math
from pathlib import Path
if not __debug__: raise RuntimeError('Assertions required')
def check(load,code):
    root=Path('private/captures')/str(load)
    d=json.loads((Path('private/references')/code/'calculations.json').read_text())
    text=(Path('inputs')/code/'evidence.txt').read_bytes()
    assert hashlib.sha256(text).hexdigest()==d['input_sha256']
    lines=text.decode().splitlines()
    def table(name,following):
        return list(csv.DictReader(lines[lines.index(name)+1:lines.index(following)]))
    visible=table('series','intervals')
    intervals=table('intervals','totals')
    assert all(len([r for r in intervals if r['role']==x])>0 for x in ('TX','RX'))
    s=float(intervals[0]['start_s'])
    e=max(float(r['end_s']) for r in intervals if r['role']=='TX')
    assert d['windows']['sending']==[s,e]
    for name,(u,v) in d['windows'].items():
        for key,z in d['stats'][name].items():
            subset=[(float(row['t_s']),float(row['value'])) for row in visible
                    if u<=float(row['t_s'])<v and row['source']+'.'+row['metric']==key]
            assert z['times']==[t for t,y in subset] and len(subset)==z['n']
            if subset:
                ys=sorted(y for t,y in subset)
                assert [z['minimum'],z['median'],z['maximum']]==[ys[0],(ys[(len(ys)-1)//2]+ys[len(ys)//2])/2,ys[-1]]
            else:
                assert z['minimum']==z['maximum']==z['median']==None
    with (root/'series.csv').open() as f:
        rows=list(csv.DictReader(f))
    def records(key,src=None):
        return {float(r['t_s']):float(r['value']) for r in rows if r['metric']==key and
            (src is None or r['source']==src) and 0<=float(r['t_s'])<195 and math.isfinite(float(r['value']))}
    def baseline(data):
        return statistics.median(v for t,v in data.items() if s-18<=t<s)
    rate=records('pilot_rtp_rx_packets_per_second')
    jitter=records('pilot_rtp_rx_jitter_ms')
    minimum=.9*baseline(rate)
    maximum=1.1*baseline(rate)
    limit=baseline(jitter)+5
    def runs(grid):
        groups=[]
        for t,ok in sorted(grid):
            if ok:
                if not groups or not groups[-1] or not 2<=t-groups[-1][-1]<=4:
                    groups.append([])
                groups[-1].append(t)
            else:groups.append([])
        return [[g[0],g[-1],len(g)] for g in groups if len(g)>=3]
    ts=sorted(t for t in rate if s<=t and t in jitter)
    assert d['low_runs']==runs((t,rate[t]<minimum) for t in ts)
    assert d['jitter_runs']==runs((t,jitter[t]>limit) for t in ts)
    normal={t:minimum<=rate[t]<=maximum and jitter[t]<=limit for t in ts}
    assert d['sustained_normal']==runs(normal.items())
    for width in (15,30):
        z=d['final'+str(width)]
        present=[t for t in ts if t>=195-width]
        assert z['n']==len(present) and z['in_band']==sum(normal[t] for t in present)
    out=records('pilot_wan_egress_bits_per_second','R1-IOL')
    inc=records('pilot_wan_ingress_bits_per_second','R2-IOL')
    pairs=[]
    choices=set(inc)
    for t in sorted(out):
        available=[v for v in choices if abs(t-v)<=2]
        if available:
            best=min(available,key=lambda v:(abs(t-v),v))
            choices.remove(best)
            pairs.append([(t+best)/2,out[t],inc[best],t,best])
    assert pairs==d['paired_wan']
    assert d['pressure']==runs((t,y>=112500 and x-y>=10000) for t,x,y,a,b in pairs if s<=a<e and s<=b<e)
    bo,bi=baseline(out),baseline(inc)
    assert d['excess_after_smoothing']==runs((t,y>=bi+10000 and abs(x-bo)<=.1*bo) for t,x,y,a,b in pairs if a>=e+15 and b>=e+15)
    print(code, 'all visible windows, medians, trigger runs, tail counts and WAN pairing reproduced')
for case in [(20,'K7D'),(60,'Q2F'),(100,'B9N')]:
    check(*case)
