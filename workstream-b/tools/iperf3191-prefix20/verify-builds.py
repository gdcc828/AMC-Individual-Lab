"""Compare two complete output directories and account for all archived source edits."""
import hashlib
from pathlib import Path
import sys
import tarfile
import tempfile
import subprocess as sp

primary,other=map(Path,sys.argv[1:])
def digest(data):
    return hashlib.sha256(data).hexdigest()
def tree(root):
    return {str(p.relative_to(root)):digest(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
first=tree(primary)
if first!=tree(other):
    raise SystemExit('builds differ')
print('Byte-identical files across clean builds:',len(first))
for f,h in sorted(first.items()):
    print(h,f)
sp.run(['sha256sum','-c','SOURCE.sha256'],check=True)
with tempfile.TemporaryDirectory() as d:
    root=Path(d)/'iperf-3.19.1'
    with tarfile.open('iperf-3.19.1.tar.gz') as tar:
        tar.extractall(d,filter='data')
    before=tree(root)
    sp.run(['patch','--fuzz=0','-p1','-d',root],stdin=open('prefix20.patch','rb'),check=True)
    after=tree(root)
    changed={k for k in set(before)|set(after) if before.get(k)!=after.get(k)}
    if changed!={'src/iperf_api.c','src/net.c','src/net.h'}:
        raise SystemExit('scope mismatch')
    for variant,state in [('stock',before),('prefix20',after)]:
        expected={f:h for h,f in (s.split() for s in (primary/variant/'source.sha256').read_text().splitlines())}
        if expected!={k:state[k] for k in changed}:
            raise SystemExit('source hash mismatch')
    print('Only these source files differ:',', '.join(sorted(changed)))
