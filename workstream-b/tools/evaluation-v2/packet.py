"""Stage controller-only support in a blind review directory without assignment metadata."""
from pathlib import Path
import os,json,hashlib
from audit_archive import check,sha,require,get
os.umask(0o077)
def copy(source,target):
    data=source.read_bytes()
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():
        with target.open('xb') as f:f.write(data)
        target.chmod(0o400)
    require(data==target.read_bytes(),'review copy differs')
def packet():
    proof=check()
    base=Path('../formal-rc1')
    root=Path('adjudication')
    for f in ('prompt.txt','rubric.md','reference.md'):
        copy(base/'freeze'/f,root/'materials'/f)
    for code in ('K7D','Q2F','B9N'):
        dest=root/'materials'/code
        copy(base/'inputs'/code/'evidence.txt',dest/'evidence.txt')
        for f in ('diagnosis.md','calculations.json'):
            copy(base/'private/references'/code/f,dest/f)
    require(len(get('private/unblinding.json'))==sum(x['disposition']=='accepted' for x in proof),'archive')
    print('Review materials checked')
if __name__=='__main__': packet()
