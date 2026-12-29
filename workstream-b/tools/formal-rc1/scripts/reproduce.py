"""Offline compilation and independent replay of frozen artifacts from primary inputs."""
from pathlib import Path
import tempfile, json, shutil, sys, csv
import contextlib,io
from readback import sha
from measure import describe
from verify_visible import verify
from package import render,IDS
from decision import decide
from guest import DIGEST,check_probe,HOSTS

def write(dst,blob,check):
    if check:
        assert dst.read_bytes()==blob,dst
    else:
        dst.parent.mkdir(exist_ok=True,parents=True)
        with dst.open('xb') as f:f.write(blob)

def emit(d,check):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/d.name
        p.mkdir()
        for name in ['prom.json','events.json','tx.jsonl','rx.jsonl']:
            shutil.copyfile(d/name,p/name)
        assert decide(p)['pass']
        assert {f.name for f in p.iterdir()}=={f.name for f in d.iterdir()}
        for f in sorted(p.iterdir()):
            assert f.read_bytes()==(d/f.name).read_bytes(),f.name
        blob=render(p)
    assert blob==render(d)
    parity=verify(d,blob)
    ident=IDS[d.name]
    output=Path('inputs')/ident/'evidence.txt'
    assert parity['id']==ident
    write(output,blob,check)
    ref=describe(output.read_bytes())
    write(Path('private/references')/ident/'calculations.json',dump(ref),check)
    return parity

def dump(data):
    return (json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()

def main(check):
    if not __debug__: raise RuntimeError('Assertions required')
    root=Path('private/captures')
    read=lambda f:json.loads(f.read_text())
    assert sha(Path('freeze/iperf3-prefix20').read_bytes())==DIGEST
    before=read(root/'preflight.json')
    for role,host in HOSTS.items():
        stage=read(root/(role+'-stage.json'))
        obs=read(root/(role+'-probe.txt'))
        assert obs==stage['probe'] and all(check_probe(obs,host).values()) and stage['passed']
        assert stage['sha256']==DIGEST and stage['probe_sha256']==sha(Path('passive_bind.py').read_bytes())
        clean=read(root/(role+'-cleanup.json'))
        assert clean['stock_after']==stage['stock'] and clean['removed'] and clean['idle'] and clean['stock_preserved']
    last=before['verified_at']
    results={}
    for k,i in IDS.items():
        d=root/k
        e=read(d/'events.json')
        assert e['origin']-last>=15 and all(e[field]==before[field] for field in ('config','condition','nodes','tx_hash','rx_hash'))
        last=e['origin']+e['hung_up']
        results[i]=emit(d,check)
    write(Path('private/fidelity.json'),dump(results),check)
    prompt=Path('freeze/prompt.txt').read_bytes()
    assert prompt.endswith(b'\n')
    write(Path('inputs/prompt.txt'),prompt,check)
    assert sorted(str(p.relative_to('inputs')) for p in Path('inputs').rglob('*') if p.is_file())==sorted(['prompt.txt']+[i+'/evidence.txt' for i in IDS.values()])
    assignments=[]
    with Path('freeze/schedule.csv').open() as f:
        for slot in csv.DictReader(f):
            ident=IDS[{'MM-01':'20','MM-02':'60','MM-03':'100'}[slot['case']]]
            data=(Path('inputs')/ident/'evidence.txt').read_bytes()
            assignments.append(dict(slot=slot['slot'],alias=slot['alias'],id=ident,evidence_sha256=sha(data),
                prompt_plus_evidence_sha256=sha(prompt+data)))
    assert len(assignments)==12 and {(r['alias'],r['id']) for r in assignments}=={(k,i) for i in IDS.values() for k in 'SLMO'}
    for i in IDS.values():
        assert len({r['prompt_plus_evidence_sha256'] for r in assignments if r['id']==i})==1
    write(Path('private/assignments.json'),dump(assignments),check)
    print('Three raw replays, identical exports, sample parity, leak scans, 12 assignments and cleanup verified')
if __name__=='__main__':
    assert sys.argv[1:] in (['create'],['verify'])
    main(sys.argv[1]=='verify')
