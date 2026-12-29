"""Offline gate. Snapshot the client contract and prepared request digests before inference."""
from pathlib import Path
import runpy, io, json, os, sys, subprocess, csv
from unittest.mock import patch
def sample():return b'offline proxy check'
from transport import profile,request,sha,write,now,PROXY,IDS
def read(p):return json.loads(Path(p).read_text())
root=Path('../formal-rc1')
private=Path('private')
gate=private/'readiness'
def compare_proxy(a):
    # Exercise the installed handler offline, intercepting its only outgoing POST.
    incoming=request(a,sample())
    handler=runpy.run_path(str(PROXY))['ProxyHandler']
    instance=object.__new__(handler)
    instance.path='/v1/chat/completions'
    instance.rfile=io.BytesIO(incoming)
    instance.headers={'Content-Length':len(incoming)}
    instance.wfile=io.BytesIO()
    instance.send_response=lambda n:None
    instance.send_header=lambda *args:None
    instance.end_headers=lambda:None
    with patch.dict(os.environ,THKI_API_KEY='OFFLINE'),patch('requests.post') as post:
        post.return_value.__enter__.return_value.content=b'ok'
        instance.do_POST()
        post.assert_called_once()
        args,kw=post.call_args
        assert args[0]==profile(a)['upstream'] and kw['timeout']==(15,180)
        assert not kw['stream']
        assert kw['json']=={**profile(a)['wire_options'],'messages':[{'role':'user','content':sample().decode()}]}
        assert instance.wfile.getvalue()==b'ok'
    return True
def prepare():
    assert __debug__
    assert sha(PROXY.read_bytes())==Path('proxy.sha256').read_text().strip()
    subprocess.run(['sha256sum','-c','--quiet','release.sha256'],check=True)
    subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=root,check=True)
    catalog=read(gate/'catalogue.json')
    old=Path(os.environ['AMC_QUALIFICATION_DIR'])
    assert sha((old/'HOLD.sha256').read_bytes())=='ab95ba67dee7d9d35c4e2590fb0456eb3c3a10a521c8ecd4f53cbc9f841ba450'
    subprocess.run(['sha256sum','-c','--quiet','HOLD.sha256'],cwd=old,check=True)
    profiles={}
    for a,model in IDS.items():
        proof=read(old/'private/readiness'/('probe-'+a)/'outcome.json')
        assert proof['disposition']=='accepted'
        entry,=catalog['selected'][a]
        assert entry['id']==model and entry['owned_by']==os.environ['AMC_PROVIDER_OWNER']
        pattern={'S':r'(?:openai[-/])?gpt-5\.6-sol(?:-\d{4}-\d{2}-\d{2})?',
                 'L':r'(?:openai[-/])?gpt-5\.6-luna(?:-\d{4}-\d{2}-\d{2})?',
                 'M':r'(?:mistralai[-/])?mistral-small-4-119b-2603',
                 'O':r'(?:openai[-/])?gpt-oss-120b'}[a]
        assert profile(a)['wire_options']=={'stream':False,'model':model}
        profiles[a]=dict(**profile(a),deployment_pattern=pattern,prior_input_tokens=proof['usage']['prompt_tokens'],
                         offline_proxy_shape_verified=compare_proxy(a) if a!='M' else None)
    pairs=read(root/'private/assignments.json')
    schedule=list(csv.DictReader((root/'freeze/schedule.csv').read_text().splitlines()))
    assert len(pairs)==len(schedule)==12
    assert {(p['alias'],p['id']) for p in pairs}=={(a,k) for a in IDS for k in ('K7D','Q2F','B9N')}
    for slot,r in zip(schedule,pairs):
        assert slot['slot']==r['slot'] and slot['alias']==r['alias'] and {'MM-01':'K7D','MM-02':'Q2F','MM-03':'B9N'}[slot['case']]==r['id']
        b=(root/'inputs'/r['id']/'evidence.txt').read_bytes()
        content=(root/'inputs/prompt.txt').read_bytes()+b
        assert sha(b)==r['evidence_sha256'] and sha(content)==r['prompt_plus_evidence_sha256']
        r['request_sha256']=sha(request(r['alias'],content))
    cfg=dict(utc=now(),release_sha256=sha(Path('release.sha256').read_bytes()),profiles=profiles,
          transport='single nonstreaming request, one stateless user message, no tools or added instructions',
          retries=dict(transport=1,wait_s=60,quota=1,total_max=3,quota_resume='controller after advertised reset',poll=False),
          settings='provider defaults except explicit fields, no fallback, no automatic SDK retries',
          assignments=pairs)
    write(private/'configuration.json',cfg)
    print('12 payload digests verified, 3 proxy transformations reproduced offline, 4 prior probes reused')
if __name__=='__main__':prepare()
