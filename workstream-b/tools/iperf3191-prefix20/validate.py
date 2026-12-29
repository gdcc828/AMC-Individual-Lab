"""Bounded offline tests of the exact static archives linked into the two builds."""
import concurrent.futures as cf
import csv
import hashlib
import json
from pathlib import Path
import socket
import struct
import subprocess as sp
import sys
import time

BASE = Path(__file__).resolve().parent
ART = BASE / 'artifacts'
BUILDS = ['stock', 'prefix20']

def check(flag, why):
    if not flag:
        raise AssertionError(why)

def bind_fixture(variant, role):
    a,b = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    a.settimeout(4)
    with b:
        p = sp.Popen([ART/variant/'fixture', str(b.fileno()), role],
                     pass_fds=(b.fileno(),), stdout=sp.PIPE, stderr=sp.PIPE, text=True)
    check(p.stdout.readline() == 'READY\n', 'initialization '+variant+role)
    return a,p

def read_exact(s,n):
    data=b''
    while len(data)<n:
        part=s.recv(n-len(data))
        check(part,'short frame')
        data+=part
    return data

def frame(s):
    head=read_exact(s,4)
    size=struct.unpack('!I',head)[0]
    check(0<size<4096,'invalid fixture length')
    body=read_exact(s,size)
    check(json.loads(body)['streams'][0]['packets']==1251,'fixture packet count')
    return head+body

def outcome(p):
    out,err=p.communicate(timeout=25)
    check(p.returncode==0,(p.returncode,err))
    fields=next(x for x in out.splitlines() if x.startswith('OUT ')).split()
    return int(fields[1]),int(fields[2]),float(fields[3]),tuple(map(float,fields[4:]))

def verify_result(value,role,success,expected):
    rc,code,elapsed,stats=value
    if success:
        check(rc==0 and code==0,value)
        check(stats==(375300,356100,1251,64,.006),stats)
    else:
        status={'p':(-1,114),'r':(0,0)}.get(role,(-1,117))
        check((rc,code)==status,value)
    check(expected-.12 <= elapsed <= expected+.80,(expected,value))
    return rc,code,elapsed

def pair(variant,delay):
    # The relay starts with an empty server side. Forward only native frames.
    a,c=bind_fixture(variant,'c')
    b,s=bind_fixture(variant,'s')
    with a,b:
        cfwd=frame(a)
        b.settimeout(.03)
        try:
            b.recv(1)
            raise AssertionError('server spoke before client')
        except socket.timeout:
            pass
        b.settimeout(4)
        time.sleep(delay)
        b.sendall(cfwd)
        reply=frame(b)
        a.sendall(reply)
        verify_result(outcome(c),'c',True,delay+.03)
        verify_result(outcome(s),'s',True,delay+.03)
        check(a.recv(1)==b.recv(1)==b'','unexpected trailing data')
        return cfwd,reply

def test_case(variant,role,case):
    s,p=bind_fixture(variant,role)
    with s:
        if role=='c':
            check(frame(s)==native[0],'client bytes changed')
        good=native[role=='c']
        success=False
        expected=0
        if case in ('delay-13.658','delay-19','delay-21'):
            delay=float(case.split('-')[1])
            limit=10 if variant=='stock' else 20
            time.sleep(delay)
            success=delay<limit
            expected=min(delay,limit)
            if success:
                s.sendall(good)
            else:
                check(p.poll() is not None,'still open after deadline')
                try:
                    s.sendall(good)
                except BrokenPipeError:
                    pass
        elif case=='silent':
            expected=20 if variant=='prefix20' and role in 'cs' else 10
        elif case=='eof':
            s.shutdown(socket.SHUT_WR)
        elif case=='invalid-json':
            s.sendall(struct.pack('!I',4)+b'bad!')
        elif case=='missing-fields':
            s.sendall(struct.pack('!I',2)+b'{}')
        elif case=='zero-length':
            s.sendall(bytes(4))
        elif case=='truncated-body':
            s.sendall(good[:-2])
            s.shutdown(socket.SHUT_WR)
        elif case=='truncated-prefix':
            s.sendall(good[:2])
            s.shutdown(socket.SHUT_WR)
        elif case=='late-fragment-stall':
            time.sleep(13.658)
            s.sendall(good[:1])
            expected=13.658
        elif case=='late-body-stall':
            time.sleep(13.658)
            s.sendall(good[:4])
            expected=23.658
        elif case=='body-stall':
            s.sendall(good[:4])
            expected=10
        elif case=='prefix-fragment-stall':
            time.sleep(2)
            s.sendall(good[:1])
            expected=10
        elif case=='fragment-success':
            s.sendall(good[:1])
            time.sleep(.15)
            s.sendall(good[1:])
            expected=.15
            success=True
        else:
            raise ValueError(case)
        row=verify_result(outcome(p),role,success,expected)
        if role=='s' and success:
            check(frame(s)==native[1],'server bytes changed')
        check(s.recv(1)==b'','unexpected data after exchange')
        return [variant,role,case,expected,*row,'PASS']

def outputs(variant):
    d=ART/variant
    a=d/'libiperf.a'
    names=sp.check_output(['ar','t',a],text=True).splitlines()
    members={n:hashlib.sha256(sp.check_output(['ar','p',a,n])).hexdigest() for n in names}
    cli=[sp.check_output([d/('iperf3-'+variant),arg]) for arg in ('--help','--version')]
    return members,cli

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    m,x=outputs('stock')
    n,y=outputs('prefix20')
    check(x==y,'help/version mismatch')
    changed=sorted(k for k in m if m[k]!=n[k])
    check(m.keys()==n.keys() and changed==['iperf_api.o','net.o'],changed)
    native=pair('stock',0)
    check(native==pair('prefix20',0),'ordinary native frames differ')
    print('Ordinary exchanges and CLI match. Changed objects:',changed,flush=True)
    cases=[(v,r,k) for v in BUILDS for r in 'cs' for k in (
      'delay-13.658','silent','eof','invalid-json','missing-fields','zero-length',
      'truncated-body','truncated-prefix','body-stall','prefix-fragment-stall','fragment-success')]
    cases+=[('prefix20',r,k) for r in 'cs' for k in ('delay-19','delay-21','late-fragment-stall','late-body-stall')]
    cases+=[(v,r,'silent') for v in BUILDS for r in 'pr']
    with cf.ThreadPoolExecutor(max_workers=24) as pool:
        paired=pool.submit(pair,'prefix20',13.658)
        jobs={args:pool.submit(test_case,*args) for args in cases}
        check(paired.result()==native,'delayed native frames differ')
        with (out/'cases.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['variant','role','case','expected_s','rc','i_errno','elapsed_s','verdict'])
            for args,job in jobs.items():
                try:
                    w.writerow(job.result())
                except Exception:
                    print('Failed:',args,flush=True)
                    raise
    summary=dict(ordinary_and_delayed_frames_identical=True,
          paired_exchanges=['stock immediate','prefix20 immediate','prefix20 13.658s relay delay'],
          client_server_frame_sha256=[hashlib.sha256(data).hexdigest() for data in native],
          cli_help_version_identical=True,total_objects=len(m),changed_objects=changed,
          cases_passed=len(cases),stock_objects=m,prefix20_objects=n)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('PASS:',len(cases),'single endpoint cases and 3 paired exchanges')
