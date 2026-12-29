"""Read-only proposed ledger. Never replaces or edits original QC."""
import json, math
from pathlib import Path
from accounting import ledger

def review(path):
    report=ledger(path)
    errors=[k for k,v in report['checks'].items() if not v]
    baseline=json.loads((path/'qc.json').read_text())
    if not baseline['pass'] and baseline['issues']!=['datagram_balance']:
        errors.append('review original QC')
    if not all(baseline['checks'].get(key) for key in ('tx native completion','rx native completion',
        'SNMP','sender rate','sender time','sender intervals','rx intervals','tx intervals','same_connection',
        'flow','tx config','rx config','sum_received','interval_tx_bytes','interval_rx_bytes','receiver datagrams')):
        errors.append('missing gate')
    for role in ['tx','rx']:
        log=[json.loads(line) for line in (path/(role+'.jsonl')).read_text().splitlines()]
        summary=log[-1]['data']['sum_sent' if role=='tx' else 'sum_received']
        if summary['seconds']<=0 or not math.isclose(8*summary['bytes']/summary['seconds'],
                summary['bits_per_second'],rel_tol=1e-12):
            errors.append(role+' rate rendering')
        spec=log[0]['data']['test_start']
        if any(spec[k]!=v for k,v in dict(protocol='UDP',num_streams=1,blksize=300,omit=0,
                 duration=30,reverse=0,bidir=0,interval=3,target_bitrate=1000*int(path.name)).items()):
            errors.append(role+' config')
        for index,o in enumerate(log[1:-1],1):
            v=o['data']['sum']
            b,p,l=v['bytes'],v['packets'],v['lost_packets'] if role=='rx' else 0
            if (not all(type(x)==int and x>=0 for x in (b,p,l)) or b!=300*(p-l)
                    or v['omitted'] or len(o['data']['streams'])!=1):
                errors.append(f'{role} interval {index}')
    report.update(proposed_native_ledger='hold' if errors else 'consistent',exceptions=errors)
    return report

paths=[Path('../prefix20-corrected/pilots')/str(k) for k in (20,60,100)]+[Path('pilots/100')]
if __name__=='__main__':
    print(json.dumps([review(p) for p in paths],indent=2))
