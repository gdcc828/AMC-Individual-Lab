"""Read-only native ledger and proposed exact identities for this campaign."""
import json, sys, math
from pathlib import Path

def ledger(path):
    logs={role:[json.loads(s) for s in (path/(role+'.jsonl')).read_text().splitlines()] for role in ('tx','rx')}
    checks={}
    def test(name,ok):
        checks[name]=bool(ok)
    verdict=json.loads((path/'qc.json').read_text())
    test('other_gates',all(ok for k,ok in verdict['checks'].items() if k!='datagram_balance') and
         set(verdict['issues'])<= {'datagram_balance'} and 'baseline' in verdict['checks'])
    for role,log in logs.items():
        test(role+'_sequence', [x['event'] for x in log]==['start']+['interval']*(len(log)-2)+['end'])
        iv=[x['data']['sum'] for x in log[1:-1]]
        end=log[-1]['data']
        final=end['sum_sent' if role=='tx' else 'sum_received']
        test(role+'_intervals',all(sum(i.get(key,0) for i in iv)==final[key] for key in ('packets','bytes','lost_packets')))
        test(role+'_unit',all(i['bytes']%300==0 for i in iv))
        test(role+'_order',end['streams'][0]['udp']['out_of_order']==0)
    tx,rx=[logs[r][-1]['data'] for r in ('tx','rx')]
    s,f=tx['sum_sent'],rx['sum_received']
    n,h,l=s['packets'],f['packets'],f['lost_packets']
    r,rem=divmod(f['bytes'],300)
    test('integers',all(type(x)==int for x in (n,h,l,s['bytes'],f['bytes'])) and rem==0)
    test('limits',0<h<=n<2**32 and 0<=l<=h)
    test('tx_bytes',s['bytes']==300*n)
    test('rx_bytes',r==h-l)
    test('received_matches',all(tx['sum_received'][key]==f[key] for key in ('bytes','packets','lost_packets','seconds')))
    pct=[tx['sum_received']['lost_percent'],f['lost_percent']]
    test('pct_rendering',all(math.isclose(x,100*l/y,rel_tol=1e-12) for x,y in zip(pct,(n,h))))
    return dict(case=str(path),original_issues=verdict['issues'],N=n,H=h,L=l,R=r,T=n-h,
                terminal=[h+1,n] if h<n else [],tx_rx_native_pct=pct,
                checks=checks,aggregate_consistent=all(checks.values()))

if __name__=='__main__':
    print(json.dumps([ledger(Path(p)) for p in sys.argv[1:]],indent=2))
