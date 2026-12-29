"""Small guest supervisor with a native combined stdout/stderr log."""
import shlex,subprocess,time,json,inspect

def supervise(args,status,seconds):
    start=time.time()
    t=time.monotonic()
    p=subprocess.Popen(args)
    expired=False
    try:
        p.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        expired=True
        p.kill()
        p.wait()
    with open(status,"x") as f:
        json.dump(dict(start=start,finish=time.time(),elapsed=time.monotonic()-t,code=p.returncode,timeout=expired,limit=seconds),f)

def launch(console,path,command):
    src='import json,subprocess,time,sys\n'+inspect.getsource(supervise)+'\nsupervise(sys.argv[2:],sys.argv[1],120)'
    code="exec("+repr(src)+")"
    console.linux(f'(umask 077; if test -e {path}; then previous=$(mktemp {path}.previous.XXXXXXXX) && mv -f {path} "$previous" || exit 1; fi)')
    console.linux(f'(umask 077; nohup python3 -c {shlex.quote(code)} {path}.revised-status {command} > {path} 2>&1 < /dev/null &)')
