"""One passive numeric bind. No client, connection or test data."""
import json, os, socket, subprocess, sys, time
from pathlib import Path

def listeners(ip):
    # Linux IPv4, little-endian x86_64. Retain only the requested listening socket.
    address = socket.inet_aton(ip)[::-1].hex().upper() + ':1453'  # 5203
    rows = (line.split() for line in Path('/proc/net/tcp').read_text().splitlines()[1:])
    return [r[9] for r in rows if r[1] == address and r[3] == '0A']

def probe(exe, ip):
    r = dict(address=ip, port=5203, started=time.time(), listener_inode=None,
             pid=None, terminate_requested=False, killed=False, error=None)
    p = None
    try:
        r['prior_listeners'] = listeners(ip)
        if r['prior_listeners']:
            raise RuntimeError('address already listening')
        p = subprocess.Popen([exe,'-s','-1','-B',ip,'-p','5203'],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        r['pid'] = p.pid
        for _ in range(15):
            if p.poll() is not None:
                break
            for inode in listeners(ip):
                if any(os.readlink(f) == 'socket:['+inode+']'
                       for f in Path('/proc',str(p.pid),'fd').iterdir()):
                    r['listener_inode'] = inode
                    r['listening_at'] = time.time()
                    break
            if r['listener_inode']:
                break
            time.sleep(.1)
    except Exception as exc:
        r['error'] = repr(exc)
    finally:
        if p is not None:
            if p.poll() is None:
                r['terminate_requested'] = True
                p.terminate()
            try:
                out, err = p.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                r['killed'] = True
                p.kill()
                out, err = p.communicate()
            r.update(stdout=out.decode(errors='backslashreplace'), stderr=err.decode(errors='backslashreplace'),
                     code=p.returncode, reaped_at=time.time(), pid_absent=not Path('/proc',str(p.pid)).exists())
        try:
            r['remaining_listeners'] = listeners(ip)
            check = subprocess.run(['pidof','iperf3'],capture_output=True,text=True)
            r['pidof'] = dict(code=check.returncode,stdout=check.stdout,stderr=check.stderr)
        except Exception as exc:
            r['check_error'] = repr(exc)
    return r

if __name__ == '__main__':
    print(json.dumps(probe(*sys.argv[1:])))
