"""Recompute the published analyses offline. No network or local credentials."""
from collections import Counter
import csv
import hashlib
import json
from math import isclose
from pathlib import Path
from statistics import median, mean
import sys

if not __debug__:
    raise SystemExit("Use Python without -O for verification.")
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'workstream-b/tools/reference'))
from measure import describe

def load(path):
    return json.loads((root/path).read_bytes())

def compare(row, **values):
    for key, value in values.items():
        actual = row[key]
        if isinstance(value, float) and actual is not None:
            assert isclose(actual, value, abs_tol=1e-10, rel_tol=1e-12), (key, actual, value)
        else:
            assert actual == value, (key, actual, value)

def subset(rows, group, keys):
    return [r for r in rows if all(group[k]=='All' or r[k]==group[k] for k in keys)]

def rates(tp, fn, fp):
    return dict(tp=tp, fn=fn, fp=fp, precision=tp/(tp+fp) if fp is not None and tp+fp else None,
                recall=tp/(tp+fn), micro_f1=2*tp/(2*tp+fn+fp) if fp is not None else None)

counts = 'mcp_tool_calls technical_errors cli_syntax_errors policy_denials mcp_request_timeouts safety_scope_anomalies'.split()
def timing(a):
    from datetime import datetime
    def elapsed(start,end):
        return round((datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds(),3)
    with (root/'workstream-a/service-windows.csv').open() as stream:
        windows = list(csv.DictReader(stream))
    start,end = windows[0]['start'],windows[-1]['end']
    service = round(sum(elapsed(w['start'],w['end']) for w in windows),3)
    wall = elapsed(start,end)
    events = a['tables']['dispatches']
    known = [r for r in events if r['diagnosis_seconds'] is not None]
    active = round(sum(r['diagnosis_seconds'] for r in known),6)
    accepted = round(sum(r['diagnosis_seconds'] for r in known if r['category']=='accepted'),6)
    quota = a['tables']['quota']
    for q in quota:
        compare(q,blocked_seconds=elapsed(q['blocked_utc'],q['released_utc']))
    compare(a['timing'],started_utc=start,closed_utc=end,wall_seconds=wall,service_seconds=service,
            service_invocations=len(windows),validation_stops=dict(Counter(w['validation_stop'] for w in windows if w['validation_stop'])),
            between_invocations_seconds=round(wall-service,3),timed_dispatches=len(known),
            accepted_diagnosis_seconds=accepted,recorded_diagnosis_seconds=active,
            recorded_nonaccepted_seconds=round(active-accepted,6),
            service_without_recorded_diagnosis_seconds=round(service-active,6),
            accepted_diagnosis_fraction_of_wall=accepted/wall,recorded_fraction_of_wall=active/wall,
            quota_window_seconds=round(sum(q['blocked_seconds'] for q in quota),3),
            unknown_duration_dispatches=[r['dispatch'] for r in events if r['category']=='infrastructure'])
    print('A timing matched',len(windows),'service intervals and',len(quota),'quota windows')

def costs(rows):
    times = [r['diagnosis_seconds'] for r in rows]
    calls = [r['mcp_tool_calls'] for r in rows]
    totals = {k:sum(r[k] for r in rows) for k in counts+['total_tool_calls','local_tool_rejections','session_timeouts']}
    return dict(diagnosis_seconds=round(sum(times),6), mean_seconds=round(sum(times)/len(rows),6),
                median_seconds=round(median(times),6), mean_mcp_calls=round(mean(calls),6),
                median_mcp_calls=median(calls), **totals)

def final3(a):
    t = a['tables']
    with (root/'workstream-a/prompt-and-scoring/scoring-ledger.csv').open(encoding='utf-8',newline='') as f:
        ledger = {int(r['dispatch']):r for r in csv.DictReader(f)}
    runs = t['per-run-results']
    blocks = Counter(r['block'] for r in runs)
    assert len(ledger)==len(runs)==60 and len(a['slots'])==63 and sum(n==3 for n in blocks.values())==18
    assert len(t['per-run-per-fault'])==120
    for r in runs:
        decision = ledger[r['dispatch']]
        assert r['matched']==(blocks[r['block']]==3) and decision['slot_id']==r['slot_id']
        faults = [p for p in t['per-run-per-fault'] if p['dispatch']==r['dispatch']]
        assert len(faults)==r['opportunities']=={'TOP-01':3,'TOP-02':1,'TOP-03':2}[r['topology']]
        fp = len(decision['false_causes'].split(' / ')) if decision['false_causes'] else 0
        for rubric in ('strict','permissive'):
            hits = set(decision[rubric+'_tp'].split())
            assert hits=={p['fault'] for p in faults if p[rubric]=='TP'}
            scores = rates(len(hits),len(faults)-len(hits),fp)
            compare(r,**{rubric+'_'+k:v for k,v in scores.items()})
    for name in ('diagnostics','operations','fault-detection'):
        for g in t[name]:
            sub = subset(runs,g,['topology','model'])
            if g['cohort']=='matched':
                sub = [r for r in sub if r['matched']]
            n = sum(r['opportunities'] for r in sub)
            if name=='operations':
                compare(g,runs=len(sub),opportunities=n,**costs(sub))
                continue
            rub = g['rubric']
            if name=='fault-detection':
                tp = sum(g['fault'] in ledger[r['dispatch']][rub+'_tp'].split() for r in sub)
                compare(g,opportunities=len(sub),detection_rate=tp/len(sub),**rates(tp,len(sub)-tp,None),
                        **{'whole_run_'+k:v for k,v in costs(sub).items()})
            else:
                tp = sum(r[rub+'_tp'] for r in sub)
                fp = sum(r[rub+'_fp'] for r in sub)
                score = rates(tp,n-tp,fp)
                compare(g,runs=len(sub),opportunities=n,**score)
                if g['topology']=='All':
                    print('A',g['cohort'],g['model'],rub,len(sub),'runs',n,'opportunities',tp,fp,n-tp,'TP/FP/FN',format(score['micro_f1'],'.1%'))
    for g in t['reliability']:
        slots = subset([dict(s,topology=s['slot_id'][:6]) for s in a['slots']],g,['topology','model'])
        ids = {s['slot_id'] for s in slots}
        events = [e for e in t['dispatches'] if e['slot_id'] in ids]
        known = [e for e in events if e['diagnosis_seconds'] is not None]
        cat = Counter(e['category'] for e in events)
        first = sum(s['ordinary_1_dispatch']==s['accepted_dispatch'] for s in slots)
        instant = sum(next(e for e in events if e['slot_id']==sid)['category']=='accepted' for sid in ids)
        retry = sum(bool(s['ordinary_2_dispatch']) for s in slots)
        post = sum(e['postflight'] for e in events)
        compare(g,planned=len(slots),accepted=cat['accepted'],unfilled=len(slots)-cat['accepted'],
                first_ordinary_accepted=first,first_ordinary_rate=first/len(slots),
                first_dispatch_accepted=instant,first_dispatch_rate=instant/len(slots),
                ordinary_executions=len(slots)+retry,ordinary_retries=retry,retry_accepted=cat['accepted']-first,
                dispatches=len(events),quota_interruptions=cat['quota'],http_429=sum(e['http_status']==429 for e in events),
                http_503=cat['http_503'],infrastructure_interruptions=cat['infrastructure'],
                preflight_interruptions=cat['preflight_rejection'],session_timeouts=cat['session_timeout'],
                postflights=post,incomplete_postflights=cat['postflight_incomplete'],
                postflight_failure_rate=cat['postflight_incomplete']/post,
                host_br_failures=sum(e['postflight_failed_node']=='HOST-BR' for e in events),
                r1_failures=sum(e['postflight_failed_node']=='R1' for e in events),
                timed_dispatches=len(known),recorded_diagnosis_seconds=round(sum(e['diagnosis_seconds'] for e in known),6),
                **{'recorded_'+k:sum(e[k] for e in known) for k in counts})
    print('A checked', {k:len(t[k]) for k in ['diagnostics','operations','fault-detection','reliability']})

def multimedia(b):
    t = b['tables']
    ledger = t['final_ledger']
    rulings = {(r['report'],r['dimension']):r['score'] for r in t['ratification']}
    assert len(ledger)==72 and len(rulings)==5 and len(t['report_scores'])==12
    for name, fields in [('final_ledger', ('first', 'second', 'final')), ('ratification', ('score',))]:
        with (root / 'workstream-b/adjudication' / (name + '.csv')).open(encoding='utf-8', newline='') as stream:
            decisions = list(csv.DictReader(stream))
        def key(row):
            return row['report'], row['case'], row['dimension']
        def values(records):
            return {key(row): tuple(int(row[f]) for f in fields) for row in records}
        assert len(decisions) == len(t[name]) == len(values(decisions))
        assert values(decisions) == values(t[name]), name
    matrix = [[0]*3 for _ in range(3)]
    for cell in ledger:
        matrix[cell['first']][cell['second']] += 1
        key = cell['report'],cell['dimension']
        assert cell['final']==rulings.get(key,cell['second'])
    def kappa(power):
        observed = expected = 0
        for i in range(3):
            for j in range(3):
                weight = abs(i-j)**power if i!=j else 0
                observed += weight*matrix[i][j]
                expected += weight*sum(matrix[i])*sum(row[j] for row in matrix)/len(ledger)
        return 1-observed/expected
    compare(b['agreement'],total=72,exact=sum(matrix[i][i] for i in range(3)),
            matrix=matrix,kappa=kappa(0),linear_weighted_kappa=kappa(1))
    print(f"B reader agreement {sum(matrix[i][i] for i in range(3))}/{len(ledger)}, "
          f"kappa {kappa(0):.4f}, linearly weighted {kappa(1):.4f}")
    cells = []
    for r in t['report_scores']:
        group = [c for c in ledger if c['report']==r['report'] and c['case']==r['evidence_id']]
        points = {c['dimension']:c['final'] for c in group}
        assert len(points)==6
        score = sum(points.values())
        print(f"B {r['report']} {r['scenario']} {r['model']} {score}/12")
        compare(r,earned=score,possible=12,percent=round(score/12*100,2),NA=0,**points)
        cells.extend(dict(c,model=r['model'],scenario=r['scenario']) for c in group)
    for g in t['breakdown']:
        sub = subset(cells,g,['model','scenario','dimension'])
        earned = sum(c['final'] for c in sub)
        n = len({c['report'] for c in sub})
        compare(g,reports=n,scheduled=n,NA=0,earned=earned,possible=2*len(sub),percent=round(earned/(2*len(sub))*100,2))
        if g['dimension']==g['scenario']=='All':
            print('B',g['model'],earned,'/',2*len(sub))
    for g in t['performance']:
        sub = subset(t['execution'],g,['model'])
        times = [r['elapsed_s'] for r in sub]
        compare(g,accepted=len(sub),attempts=sum(r['attempt'] for r in sub),
                **{k+'_s':round(fn(times),3) for k,fn in zip(['min','mean','median','max','sum'],[min,mean,median,max,sum])},
                **{k+'_tokens':sum(r[k+'_tokens'] for r in sub) for k in ['prompt','completion','reasoning','total']})
    hashes = load('workstream-b/reference-digests.json')
    for s in b['scenarios']:
        ident = s['evidence_id']
        result = describe((root/'explorer/evidence/multimedia'/(ident+'.txt')).read_bytes())
        payload = (json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
        assert hashlib.sha256(payload).hexdigest()==hashes[ident]
        assert payload == (root / 'workstream-b/references' / ident / 'calculations.json').read_bytes()
        u = s['udp_accounting']
        assert u['N']==u['R']+u['L']+u['T'] and u['H']==u['N']-u['T']
        print('B',ident,'reference matched. Median sending RTP pps',result['stats']['sending']['C.rtp_pps']['median'])
    print('B checked', {k:len(t[k]) for k in ['report_scores','breakdown','performance','final_ledger']})

if __name__=='__main__':
    data = load('explorer/dataset.json')
    final3(data['workstream_a'])
    timing(data['workstream_a'])
    multimedia(data['workstream_b'])
