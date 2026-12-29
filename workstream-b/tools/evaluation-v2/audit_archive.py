"""Offline cross-check without the acquisition client's extraction or control functions."""
from pathlib import Path
from datetime import datetime
import re, csv, hashlib, json, os, subprocess, sys
def sha(x):return hashlib.sha256(x).hexdigest()
def get(f):return json.loads(Path(f).read_bytes())
def require(flag,why):
    if not flag:raise ValueError(why)
def check():
    root=Path('../formal-rc1')
    for m in ['BASELINE.sha256','release.sha256','CONFIG.sha256']:
        subprocess.run(['sha256sum','-c','--quiet',m],check=True)
    subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=root,check=True)
    schedule=list(csv.DictReader((root/'freeze/schedule.csv').read_text().splitlines()))
    cfg=get('private/configuration.json')
    runs=Path('private/runs')
    require(sorted(d.name for d in runs.iterdir() if d.is_dir())==[f'{i:02}' for i in range(1,13)],'schedule coverage')
    proof=[]
    seen=set()
    last=None
    for s in schedule:
        k=s['slot']; a=s['alias']
        i={'MM-01':'K7D','MM-02':'Q2F','MM-03':'B9N'}[s['case']]
        expected=cfg['profiles'][a]
        payload=(root/'freeze/prompt.txt').read_bytes()+(root/'inputs'/i/'evidence.txt').read_bytes()
        assignment=cfg['assignments'][int(k)-1]
        require(sha(payload)==assignment['prompt_plus_evidence_sha256'] and assignment['alias']==a,'assignment')
        tries=sorted((runs/k).iterdir())
        require(1<=len(tries)<=3,'attempt count')
        for n,d in enumerate(tries,1):
            require(d.name==f'attempt-{n}','attempt order')
            subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=d,check=True)
            st=get(d/'start.json'); res=get(d/'outcome.json')
            require(res['start_sha256']==sha((d/'start.json').read_bytes()),'start integrity')
            req=get(d/'request.json')
            models=dict(S='openai-gpt-5.6-sol',L='openai-gpt-5.6-luna',O='openai-gpt-oss-120b',M='mistralai-mistral-small-4-119b-2603')
            opts={'stream':False,'model':models[a]}
            require(st['profile']=={k:expected[k] for k in st['profile']} and st['profile']['wire_options']==opts,'wire')
            upstream='https://' + os.environ["AMC_PROVIDER_HOST"] + '/api/v1/chat/completions'
            require(st['profile']['url']==(upstream if a=='M' else 'http://127.0.0.1:8765/v1/chat/completions') and st['profile']['upstream']==upstream,'endpoint')
            require(st['proxy_file_sha256']==(None if a=='M' else Path('proxy.sha256').read_text().strip()) and st['python_file_sha256']==sha(Path('transport.py').read_bytes()),'client files')
            require(st['profile']['wall_s']==180 and st['profile']['connect_s']==15 and not st['profile']['tools'],'policy')
            require(req==dict(**opts,messages=[{'role':'user','content':payload.decode()}]),'scope')
            require(st['message_sha256']==sha(payload) and st['request_sha256']==assignment['request_sha256']==sha((d/'request.json').read_bytes()),'request integrity')
            require(st['profile']['route']==('thki' if a=='M' else 'thki_proxy'),'route')
            require(st['label']==f'formal-{k}-{n}','label')
            t=datetime.fromisoformat(st['utc']); end=datetime.fromisoformat(res['utc'])
            require((last is None or t>=last) and t<end,'overlap or clock anomaly')
            if n>1:
                require((t-last).total_seconds()>=60 and n<=2,'retry bound')
            last=end
            body=(d/'response.bin').read_bytes()
            require(len(body)==res['response_bytes'] and sha(body)==res['response_sha256'],'response integrity')
            require(res['elapsed_s']<=180.2 and abs(res['elapsed_s']-(end-t).total_seconds())<1,'deadline bookkeeping')
            disposition=res['disposition']
            if disposition in ['accepted','model_failure']:
                raw=json.loads(body)
                require(res['http']==200 and raw['model']==res['returned_model'] and
                        re.fullmatch(expected['deployment_pattern'],raw['model'],re.I) and
                        raw.get('system_fingerprint')==res['fingerprint'],'response identity')
                require(raw['id'] not in seen and raw['id']==res['response_id'],'duplicate response ID')
                seen.add(raw['id'])
                choice,=raw['choices']
                msg=choice['message']
                require(raw.get('usage')==res['usage'] and choice['finish_reason']==res['finish'],'metadata')
                if isinstance(msg.get('content'),str):
                    require(msg['content'].encode()==(d/'terminal.txt').read_bytes() and
                            sha(msg['content'].encode())==res['terminal_text_sha256'],'text preservation')
                accepted=(choice['finish_reason']=='stop' and not msg.get('tool_calls') and not msg.get('function_call')
                    and msg.get('role')=='assistant' and bool((msg.get('content') or '').strip()))
                require(accepted==(disposition=='accepted') and n==len(tries),'disposition')
                usage=raw.get('usage') or {}

            else:
                require(disposition=='transport' and (res['phase']=='connect' or (res['phase']=='complete' and 500<=res['http']<600)),'manual disposition review')
            proof.append(dict(model=res['returned_model'],fingerprint=res['fingerprint'],finish=res['finish'],http=res['http'],start=st['utc'],end=res['utc'],slot=k,attempt=n,id=i,sha256=sha(body),disposition=disposition,elapsed_s=res['elapsed_s'],usage=res['usage']))
    require(len({x['slot'] for x in proof})==12,'coverage')
    return proof
if __name__=='__main__':
    os.umask(0o077)
    x=check()
    dest=Path('private/verified.json')
    if dest.exists():require(x==get(dest),'archive changed')
    else:
        with dest.open('x') as out:json.dump(x,out,indent=2)
    print('Independent offline replay verified',len(x),'attempts and',sum(a['disposition']=='accepted' for a in x),'accepted reports')
