"""RC1 formal acquisition. Stop for review on a technical rejection."""
import fcntl, json, os, signal, sys, time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from contextlib import ExitStack
from export import export
ROOT=Path('private/captures')

LAB=os.environ.get('AMC_LAB_ID')
WAN=os.environ.get('AMC_WAN_ID')
def check(ok,why):
    if not ok:
        raise RuntimeError(why)

def prom(expr, **args):
    with urlopen('http://127.0.0.1:19090/api/v1/query?'+urlencode(dict(query=expr,**args)),timeout=10) as r:
        return json.load(r)['data']['result']

def health():
    result={}
    for name,n in [('up{job="pilot-router-snmp"}',2),('asterisk_up',1),('pilot_rtp_source_up',1),
                   ('pilot_udp_source_up',2),('up{job="pilot-media-workload"}',1)]:
        result[name]=[float(x['value'][1]) for x in prom(name)]
        check(result[name]==[1]*n, name+' unavailable')
    for direction,r in [('egress','R1'),('ingress','R2')]:
        name=f'pilot_wan_{direction}_bits_per_second{{router="{r}-IOL"}}'
        result[name]=[float(x['value'][1]) for x in prom(name)]
        check(len(result[name])==1 and result[name][0]<5000,'WAN not idle')
    return result

def snapshot(t0):
    names='up|asterisk_up|asterisk_calls_active|asterisk_channels|pilot_.*|ifHC(In|Out)Octets|if(In|Out)Discards'
    rows=prom('{__name__=~"'+names+'"}[225s]',time=t0+200)
    return [r for r in rows if not r['metric']['__name__'].startswith('if') or
            (r['metric'].get('router'),r['metric'].get('ifName')) in [('R1-IOL','Et0/1'),('R2-IOL','Et0/0')]]

def clock(c):
    start=time.time()
    guest=float(c.linux("python3 -c 'import time; print(time.time())'"))
    finish=time.time()
    return dict(offset=guest-(start+finish)/2,error=(finish-start)/2,utc=finish)

def run(k,a,b,controls,traffic,wan,info):
    import guest
    path=ROOT/str(k)
    for lower in (20,60):
        if lower<k:
            check(json.loads((path.parent/str(lower)/'decision.json').read_text())['pass'],'previous validation not accepted')
    path.mkdir(parents=True,exist_ok=False)
    def save():
        (path/'events.json').write_text(json.dumps(info,indent=2))
    t=time.monotonic()
    info['origin']=time.time()
    def mark(name):
        info[name]=time.monotonic()-t
        save()
        print(k,name,round(info[name],3),flush=True)
    def until(at):
        time.sleep(max(0,t+at-time.monotonic()))
    pair=None
    save()
    try:
        until(15)
        pair=controls.confirm_call(a,lambda:mark('dial'))
        mark('confirmed')
        until(21)
        info['rtp_baseline']=guest.audio_headers(b)
        save()
        until(44.7)
        mark('launch')
        traffic.start(b,a,k,30)
        mark('connected')
        until(178)
        info['rtp_tail']=guest.audio_headers(b)
        save()
        until(195)
    finally:
        try:
            if pair:
                mark('hangup_request')
                check(controls.hangup_owned(a,pair),'bridge ended early')
                mark('hung_up')
        finally:
            for c,role,log in [(a,'tx',traffic.TX_LOG),(b,'rx',traffic.RX_LOG)]:
                info[role+'_running']=bool(c.linux('pidof iperf3 || :'))
                if info[role+'_running']:
                    c.linux(f'for p in $(pidof iperf3); do test "$(readlink /proc/$p/fd/1)" = {log} && kill "$p"; done; :')
                if 'launch' in info:
                    (path/(role+'.jsonl')).write_text(traffic.read_log(c,log) or '')
                    raw=c.linux(f'cat {log}.revised-status 2>/dev/null || :')
                    info[role+'_process']=json.loads(raw) if raw else None
                info[role+'_after']=clock(c)
                save()
            controls.ready(a)
            check(all(not c.linux('pidof iperf3 || :') for c in (a,b)),'traffic active')
            info['idle_verified']=True
            info['condition_after']=wan.get_condition()
            info['config_after']=guest.config(a)
            for c,role in [(a,'tx'),(b,'rx')]:
                info[role+'_hash_after']=guest.integrity(c,json.loads(guest.stagefile(role).read_text()))
            info['wall_drift']=time.time()-info['origin']-(time.monotonic()-t)
            save()
            until(201)
            (path/'prom.json').write_text(json.dumps(snapshot(info['origin'])))
    export(path)

def main(action):
    check(LAB and WAN, 'set AMC_LAB_ID and AMC_WAN_ID')
    check(action in ('boot','status','stop','stage','cleanup','check','20','60','100'),'command')
    if action.isdigit():
        check(not (ROOT/action).exists(),'attempt exists')
        previous=[str(k) for k in (20,60) if k<int(action)]
        for k in previous:
            check(json.loads((ROOT/k/'decision.json').read_text())['pass'],'previous hold')
            event=json.loads((ROOT/k/'events.json').read_text())
            check(time.time()-event['origin']-event['hung_up']>=15,'rate window reset')
    import console, traffic, demo
    from guest import launch
    traffic.launch=launch
    from virl2_client import ClientLibrary
    client=ClientLibrary(os.environ['CML_URL'],os.environ['CML_USERNAME'],os.environ['CML_PASSWORD'],
                         ssl_verify=os.getenv('CML_VERIFY_SSL','true').lower() in ('true','1','yes'))
    lab=client.join_existing_lab(LAB)
    check(lab.title=='VoIP-QoS-Analysis-v2','wrong lab')
    nodes={n.label:n.state for n in lab.nodes()}
    print(lab.state(),nodes,flush=True)
    if action=='status':
        print('Other active laboratories',sum(1 for other in client.all_labs() if other.id!=LAB and other.is_active()))
        return
    if action=='stop':
        lab.stop(wait=True)
        print(lab.state())
        return
    check({'desktop-0','SIP-C','R1-IOL','R2-IOL'}<=nodes.keys(),'wrong nodes')
    if action=='boot':
        if not lab.is_active():
            lab.start(wait=False)
        return
    check(all(v=='BOOTED' for v in nodes.values()),'not booted')
    wan=next(x for x in lab.links() if x.id==WAN)
    cfg=wan.get_condition()
    print('WAN',cfg['operational'],flush=True)
    check(cfg['enabled'] and cfg['operational']['bandwidth']==125,'condition')
    console.LAB=lab.title
    traffic.RX_LOG,traffic.TX_LOG='/tmp/amc-v2-iperf-rx.jsonl','/tmp/amc-v2-iperf-tx.jsonl'
    with ExitStack() as stack:
        lock=stack.enter_context((Path.home()/'.config/amc-voip-qos-v2/demo.lock').open('a'))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def connect(label):
            return stack.enter_context(console.Console(label))
        a,b=connect('desktop-0'),connect('SIP-C')
        import guest
        guest.ROOT=ROOT
        guest.CANDIDATE=Path('freeze/iperf3-prefix20')
        if action=='cleanup':
            for c,role in [(a,'tx'),(b,'rx')]:
                guest.cleanup(c,role)
            demo.ready(a)
            print('Asterisk idle')
            return
        demo.ready(a)
        if action=='stage':
            ROOT.mkdir(exist_ok=False)
            guest.prepare(a,b)
            return
        info=dict(nodes=nodes,condition=cfg,config=guest.config(a))
        for c,role in [(a,'tx'),(b,'rx')]:
            meta=json.loads(guest.stagefile(role).read_text())
            check(meta['passed'],'compatibility')
            c.exe=guest.executable(meta)
            info[role+'_hash']=guest.integrity(c,meta)
            info[role+'_route']=guest.ready(c,role)
            info[role+'_version']=c.linux(c.exe+' --version | head -1')
            check('iperf' in info[role+'_version'] and not c.linux('pidof iperf3 || :'),'iperf readiness')
            info[role+'_before']=clock(c)
            print(role,info[role+'_version'],info[role+'_before'])
        for c,log in ((a,traffic.TX_LOG),(b,traffic.RX_LOG)):
            status=log+'.revised-status'
            if action in ('20','60','100'):
                c.linux(f'if test -e {status}; then prev=$(mktemp {status}.previous.XXXXXXXX) && mv -f {status} "$prev"; fi')
        check(not b.linux(traffic.LISTENER),'busy receiver')
        info['health']=health()
        print(info['health'],flush=True)
        if action=='check':
            initial=json.loads(Path(os.environ['AMC_RC1_PREFLIGHT']).read_text())
            check(all(info[k]==initial[k] for k in ['tx_hash','rx_hash','config','condition','nodes']),'approved setup mismatch')
            check(not (ROOT/'preflight.json').exists(),'preflight already saved')
            info['verified_at']=time.time()
            guest.write((ROOT/'preflight.json'),info)
            print('Source settings',info['config'].splitlines()[1:])
        if action in ('20','60','100'):
            prior=json.loads((ROOT/'preflight.json').read_text())
            check(info['config']==prior['config'] and info['condition']==prior['condition'],'configuration drift')
            check(all(info[r+'_before']['error']<.5 for r in ('tx','rx')),'clock uncertainty')
            check(time.time()-prior['verified_at']>=15,'warmup')
            run(int(action),a,b,demo,traffic,wan,info)
            from decision import decide
            if not decide(ROOT/action)['pass']:
                raise SystemExit(1)

if __name__=='__main__':
    def interrupt(*args):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,interrupt)
    main(sys.argv[1])
