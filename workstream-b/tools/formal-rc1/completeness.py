"""Audit finite native slots. No sample values are imputed."""
import csv,json,math,sys
from pathlib import Path

PHASES=[(0,15,4),(15,45,9),(45,75,9),(75,195,38)]
def assess(rows,start,end,verified):
    gaps=[]
    bad=[]
    samples={}
    lost={}
    affected={}
    def require(ok,label):
        if not ok:
            bad.append(label)
    def grid(src,metric,health=None):
        data=sorted((float(r['t_s']),float(r['value'])) for r in rows
                    if r['source']==src and r['metric']==metric and 0<=float(r['t_s'])<195)
        label=src+' '+metric
        if not data:
            gaps.append(dict(stream=label,interval=[0,195],reason='absent'))
            bad.append(label+' absent')
            return [],[]
        anchor=data[0][0]%3
        valid=[]
        missing=[]
        for i in range(65):
            t=anchor+3*i
            matches=[(u,v) for u,v in data if abs(u-t)<=.25]
            reason=None
            if len(matches)!=1:
                reason='absent' if not matches else 'duplicate'
                require(not matches,label+' duplicate')
            elif not math.isfinite(matches[0][1]):
                reason='nonfinite'
            elif metric=='up' and matches[0][1]!=1:
                reason='scrape failed'
            elif health is not None and not any(abs(t-u)<=.25 for u in health):
                reason='no successful scrape'
            if reason:
                missing.append(t)
                gaps.append(dict(stream=label,expected_s=round(t,6),reason=reason))
            else:
                valid.append(matches[0])
        require(all(abs((t-anchor)/3-round((t-anchor)/3))<=.25/3+1e-8 for t,x in data),label+' ambiguous')
        times=[t for t,x in valid]
        require(len(times)>=63 and all(y-x<=6.25 for x,y in zip([0]+times,times+[195])),label+' coverage')
        require(all(y-x>3.25 for x,y in zip(missing,missing[1:])),label+' consecutive')
        if metric.startswith('ifHC'):
            require(all(x[1]<=y[1] for x,y in zip(valid,valid[1:])),label+' reset')
        return times,missing
    windows=[(u-15,u,4) for u in (start,end)]+[(u,u+15,4) for u in (start,end)]+[(165,195,9)]
    def counts(times,key):
        counts=[]
        for a,b,n in PHASES+windows:
            m=sum(a<=t<b for t in times)
            require(m>=n,f'{key} {a:.2f}–{b:.2f}')
            counts.append(m)
        return counts
    report={}
    for i,(src,raw,rate) in enumerate([('R1-IOL','ifHCOutOctets','pilot_wan_egress_bits_per_second'),
                                       ('R2-IOL','ifHCInOctets','pilot_wan_ingress_bits_per_second')]):
        health,_=grid(src,'up')
        for kind,name in [('raw',raw),('rate',rate)]:
            times,miss=grid(src,name,health if kind=='raw' else None)
            samples[i,kind]=times
            lost[i,kind]=miss
            report[src+' '+kind]=[len(times)]+counts(times,src+' '+kind)
        affected[src]=[t for t in samples[i,'rate'] if any(t-15<u<=t for u in lost[i,'raw'])]
    for kind in ('raw','rate'):
        require(all(abs(a-b)>2 for a in lost[0,kind] for b in lost[1,kind]),'joint blackout '+kind)
    available=set(samples[1,'rate'])
    pairs=[]
    for t in samples[0,'rate']:
        if available:
            u=min(available,key=lambda x:(abs(x-t),x))
            if abs(u-t)<=2:
                pairs.append((t,u))
                available.remove(u)
    times=[(t+u)/2 for t,u in pairs]
    report['paired']=[len(times)]+counts(times,'paired')
    def triple(times,a,b):
        return any(a<=x and z<b and 2<=y-x<=4 and 2<=z-y<=4 for x,y,z in zip(times,times[1:],times[2:]))
    for a,b,n in windows[:-1]:
        require(triple(times,a,b),'paired run '+str(a))
    clean=[(t+u)/2 for t,u in pairs if t not in affected['R1-IOL'] and u not in affected['R2-IOL']]
    require(triple(clean,end-15,end),'fully observed load')
    return dict(verdict=('fail' if bad else 'pass') if verified else 'unknown',issues=bad,counts=report,
                missing=gaps,affected_rates=affected)

def check(path):
    t=json.loads((path/'analysis.json').read_text())['timing']
    with (path/'series.csv').open() as f:
        result=assess(list(csv.DictReader(f)),t['start'],t['end'],t['end_basis']=='native')
    (path/'snmp.json').write_text(json.dumps(result,indent=2))
    print(path,result)
if __name__=='__main__':
    for p in sys.argv[1:]:
        check(Path(p))
