"""Apply the approved RC1 overlay to the unchanged historical comparison."""
import contextlib, io, json
from gates import evaluate
from review import review

def decide(path):
    def read(name):
        return json.loads((path/(name+'.json')).read_text())
    decision={'pass':False,'issues':[]}
    try:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                evaluate(path)
        except SystemExit as exc:
            if exc.code!=1: raise
        old=read('qc')
        decision['legacy_issues']=old['issues']
        decision['issues']=[k for k in old['issues'] if k!='datagram_balance']
        report=review(path)
        report['case']=path.name
        report['native_ledger']=report.pop('proposed_native_ledger')
        order={}
        for role in ['tx','rx']:
            data=json.loads((path/(role+'.jsonl')).read_text().splitlines()[-1])['data']
            order[role]=data['streams'][0]['udp']['out_of_order']
        report['out_of_order_native']=order
        report['duplicates_independent']=None
        report['late_arrivals_independent']=None
        report['terminal_disposition']=None if report['T'] else 'no terminal positions'
        report['limits']='Application totals only. No independent wire observation of duplicates, order, late arrivals or terminal disposition.'
        (path/'accounting.json').write_text(json.dumps(report,indent=2))
        decision['issues'].extend(report['exceptions'])
        decision['pass']=not decision['issues'] and report['native_ledger']=='consistent'
    except Exception as exc:
        decision['issues'].append(type(exc).__name__+' '+str(exc))
    (path/'decision.json').write_text(json.dumps(decision,indent=2))
    print(path.name,decision,flush=True)
    return decision
