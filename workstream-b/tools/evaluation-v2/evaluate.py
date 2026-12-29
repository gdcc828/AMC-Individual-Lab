"""One serial campaign. Never reads the private reference diagnoses."""
import json, fcntl, os, sys, time, subprocess, datetime, re
from pathlib import Path
from transport import send, request, profile, PROXY, sha, write, now
R=Path('private/runs')
F=Path('../formal-rc1')
def check(ok,why):
    if not ok: raise RuntimeError(why)
def read(p):return json.loads(Path(p).read_text())
def seal():
    for q in ('CONFIG.sha256','release.sha256'):
        subprocess.run(['sha256sum','-c','--quiet',q],check=True)
    subprocess.run(['sha256sum','-c','--quiet','INPUTS.sha256'],cwd=F,check=True)
    check(sha(PROXY.read_bytes())==Path('proxy.sha256').read_text().strip(),'proxy drift')
def run():
    check(__debug__,'assertions')
    os.umask(0o077)
    lock=(R/'.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    seal()
    cfg=read('private/configuration.json')
    blocked=set()
    for pos,a in enumerate(cfg['assignments'],1):
        slot=a['slot']
        alias=a['alias']
        target=R/slot
        expected=cfg['profiles'][alias]
        check(int(slot)==pos and all(expected[k]==v for k,v in profile(alias).items()),'contract drift')
        attempts=sorted(target.glob('attempt-*'))
        while True:
            if attempts:
                for i,x in enumerate(attempts,1):
                    check(x.name==f'attempt-{i}' and (x/'SHA256SUMS').exists(),'interrupted or unsealed attempt')
                    subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=x,check=True)
                    check(sha((x/'request.json').read_bytes())==a['request_sha256'],'attempt request mismatch')
                last=read(attempts[-1]/'outcome.json')
                state=last['disposition']
                if state in ['accepted','model_failure']:break
                if state=='quota_hold':
                    # Only a provider statement of an alias-specific quota can isolate its scope.
                    reason=(attempts[-1]/'response.bin').read_text(errors='replace').lower()
                    if expected['wire_options']['model'] in reason and re.search(r'per.model|model.specific|for (this )?model',reason):
                        blocked.add(alias)
                        print('quota hold',slot,'alias',alias,flush=True)
                        break
                    raise SystemExit('quota scope unresolved, all dispatch held')
                if state!='transport': raise SystemExit('review hold '+slot+' '+state)
                if len(attempts)>=2:
                    print('transport failure, unfilled',slot,flush=True)
                    break
                if not (last['phase']=='connect' or (last['phase']=='complete' and last['http'] in range(500,600)
                        and b'Upstream request failed' not in (attempts[-1]/'response.bin').read_bytes())):
                    raise SystemExit('no proof of upstream termination, no redispatch')
                left=datetime.datetime.fromisoformat(last['utc']).timestamp()+60-time.time()
                if left>0:time.sleep(left)
            if alias in blocked:break
            seal()
            evidence=(F/'inputs'/a['id']/'evidence.txt').read_bytes()
            msg=(F/'inputs/prompt.txt').read_bytes()+evidence
            check(sha(evidence)==a['evidence_sha256'] and sha(msg)==a['prompt_plus_evidence_sha256'] and
                  sha(request(alias,msg))==a['request_sha256'],'content integrity')
            n=len(attempts)+1
            dest=target/('attempt-'+str(n))
            result=send(alias,msg,dest,'formal-'+slot+'-'+str(n),expected['deployment_pattern'])
            attempts.append(dest)
            if result['disposition']=='identity_hold': raise SystemExit('deployment review '+slot)
    print('Schedule traversal complete, quota holds:',sorted(blocked),flush=True)
if __name__=='__main__':run()
