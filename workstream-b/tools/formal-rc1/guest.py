"""Private Alpine staging via the existing CML serial consoles."""
import base64, gzip, hashlib, json, re, shlex, struct, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from supervisor import launch as bounded_launch

CANDIDATE=Path('../iperf3191-prefix20/artifacts/prefix20/iperf3-prefix20')
DIGEST='c711e850f240a5c2c9509ed812ae3f58e3c73dfbf10a77bd6af84243ffb3e577'
ROOT=Path('pilots')
STOCK='/usr/bin/iperf3 /usr/lib/libiperf.so.0'
HOSTS={'tx':'10.10.10.10','rx':'10.10.30.10'}

def require(ok,why):
    if not ok:
        raise RuntimeError(why)
def write(file,data):
    temp=file.with_suffix('.partial')
    temp.write_text(json.dumps(data,indent=2))
    temp.replace(file)
def hashes(c):
    return c.linux('sha256sum '+STOCK)
def stagefile(role):
    return ROOT/(role+'-stage.json')
def dirname(info):
    root=info['directory']
    require(re.fullmatch('/tmp/p20[.][a-zA-Z0-9]{8}',root),'stage path')
    return root
def executable(info):
    return dirname(info)+'/iperf3'
def integrity(c,info):
    exe=executable(info)
    require(hashes(c)==info['stock'],'stock binary/library changed')
    actual=c.linux('sha256sum '+exe).split()[0]
    require(actual==DIGEST,'prefix20 digest mismatch')
    return actual

def ready(c,role):
    peer=HOSTS['rx' if role=='tx' else 'tx']
    iface='eth0' if role=='tx' else 'eth1'
    router='10.10.10.1' if role=='tx' else '10.10.30.1'
    route=c.linux('ip route get '+peer+' && ip -4 addr show dev '+iface)
    require('dev '+iface in route and HOSTS[role] in route and router in route,'route '+role)
    require(not c.linux('pidof iperf3 || :'),'traffic already running')
    return route

def stage(c,role,payload):
    dest=stagefile(role)
    info={'stock':hashes(c),'platform':c.linux('uname -m; cat /etc/alpine-release'),
          'stock_version':c.linux('/usr/bin/iperf3 --version | head -1'),'route':ready(c,role)}
    write(dest,info)
    require(info['platform'].startswith('x86_64\n3.23.') and '3.19.1' in info['stock_version'],'guest version')
    info['directory']=c.linux('umask 077; mktemp -d /tmp/p20.XXXXXXXX')
    write(dest,info)
    directory=dirname(info)
    exe=executable(info)
    for start in range(0,len(payload),700):
        chunk=payload[start:start+700]
        c.linux(f"printf %s '{chunk}' >> {directory}/transfer")
    c.linux(f'base64 -d {directory}/transfer | gzip -dc > {exe} && chmod 700 {exe}',8)
    info['sha256']=integrity(c,info)
    write(dest,info)
    info['version']=c.linux(f'{exe} --version')
    help_text=c.linux(f'{exe} --help')
    require('iperf 3.19.1' in info['version'] and all(x in help_text for x in ('--json-stream','--forceflush','--connect-timeout')),'CLI '+role)
    info['help_sha256']=hashlib.sha256(help_text.encode()).hexdigest()
    write(dest,info)
    code=Path('passive_bind.py').read_bytes()
    encoded=base64.b64encode(code).decode()
    for i in range(0,len(encoded),700):
        c.linux(f"printf %s '{encoded[i:i+700]}' >> {directory}/probe.b64")
    info['probe_sha256']=hashlib.sha256(code).hexdigest()
    require(c.linux(f'base64 -d {directory}/probe.b64 | sha256sum').split()[0]==info['probe_sha256'],'probe digest')
    raw=c.linux(f'base64 -d {directory}/probe.b64 | python3 - {exe} {HOSTS[role]}',6)
    (ROOT/(role+'-probe.txt')).write_text(raw)
    info['probe']=json.loads(raw)
    write(dest,info)
    info['checks']=check_probe(info['probe'],HOSTS[role])
    info['passed']=all(info['checks'].values())
    write(dest,info)
    print(role,info['sha256'],info['checks'],flush=True)
    require(info['passed'],'compatibility probe '+role)

def check_probe(r,ip):
    return dict(observed=not r.get('error') and not r.get('check_error'),
                numeric_listener=r['address']==ip and r['port']==5203 and r.get('prior_listeners')==[]
                    and bool(r.get('listener_inode')) and r.get('pid') is not None,
                streams=all(isinstance(r.get(k),str) for k in ('stdout','stderr')),
                terminated=r['terminate_requested'] and not r['killed'] and r.get('code')==0,
                absent=r.get('pid_absent') is True and r.get('remaining_listeners')==[] and
                    r.get('pidof')==dict(code=1,stdout='',stderr=''))

def prepare(a,b):
    blob=CANDIDATE.read_bytes()
    require(hashlib.sha256(blob).hexdigest()==DIGEST,'local digest')
    payload=base64.b64encode(gzip.compress(blob,mtime=0)).decode()
    print('Staging verified artifact on both endpoints',flush=True)
    with ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(stage,c,role,payload) for c,role in [(a,'tx'),(b,'rx')]]
        for j in jobs: j.result()

def cleanup(c,role):
    path=stagefile(role)
    if not path.exists(): return
    info=json.loads(path.read_text())
    result={'stock_after':hashes(c),'idle':not c.linux('pidof iperf3 || :')}
    if 'directory' in info:
        root=dirname(info)
        require(result['idle'],'process still active')
        c.linux(f'rm -f {root}/transfer {root}/probe.b64 {root}/iperf3 && rmdir {root} && test ! -e {root}')
        result['removed']=True
    result['stock_preserved']=result['stock_after']==info['stock']
    write(ROOT/(role+'-cleanup.json'),result)
    print(role,'cleanup',result,flush=True)
    require(result['stock_preserved'],'stock changed')

def launch(c,path,command):
    require(command.startswith('iperf3 '),'unexpected executable')
    bounded_launch(c,path,c.exe+command[len('iperf3'):])

def audio_headers(c):
    # Fixed 54-byte cap, valid RTP over 20-byte IPv4. No payloads.
    cmd="""sudo -n timeout 7 tcpdump -p -n -U -i eth1 -c 16 -s 54 -w - 'ip[0] = 0x45 and udp and src host 10.10.10.10 and dst host 10.10.30.10 and udp[4:2] = 180 and (udp[8] & 0xc0) = 0x80 and (udp[9] & 0x7f) = 0' 2>/dev/null | base64"""
    raw=base64.b64decode(c.linux(cmd,9))
    require(raw[:4]==bytes.fromhex('d4c3b2a1') and len(raw)==24+16*70,'RTP header sample')
    frames=[]
    for i in range(24,len(raw),70):
        sec,us,n,size=struct.unpack_from('<IIII',raw,i)
        require(n==54,'header length')
        seq,ts,ssrc=struct.unpack_from('!HII',raw,i+16+44)
        frames.append([sec+us/1e6,seq,ts,ssrc])
    return frames

def config(a):
    return a.linux('cd ~/voip-lab && sha256sum 1001.cfg; grep -E "^--(play-file|auto-play|add-codec|ptime)" ~/voip-lab/1001.cfg || :')
