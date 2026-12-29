"""Generate one random report order, with the key restricted to the private archive."""
import json,re,os,secrets,hashlib,sys
from pathlib import Path
from audit_archive import check,sha,require,get
os.umask(0o077)
def run():
    records=[x for x in check() if x['disposition']=='accepted']
    key=Path('private/unblinding.json')
    if not key.exists():
        secrets.SystemRandom().shuffle(records)
        linkage={f'R{i:02}':dict(slot=x['slot'],attempt=x['attempt']) for i,x in enumerate(records,1)}
        with key.open('x') as out:json.dump(linkage,out,indent=2)
        key.chmod(0o400)
    mapping=get(key)
    require(len(mapping)==len(records)==len({v['slot'] for v in mapping.values()}),'bijection')
    root=Path('adjudication/reports')
    root.mkdir(exist_ok=True,parents=True)
    listing=['report,evidence_id,lines,bytes,sha256,identity_redactions']
    for code,link in mapping.items():
        rec,=[r for r in records if r['slot']==link['slot'] and r['attempt']==link['attempt']]
        f=Path('private/runs')/link['slot']/('attempt-'+str(link['attempt']))/'terminal.txt'
        text=f.read_bytes().decode('utf8')
        pattern=r'(?i)\b(?:chatgpt|openai|mistral(?:ai)?|gpt[- _]?(?:oss|5)|luna|sol|thki|kiconnect|vllm)\b'
        blind,n=re.subn(pattern,'[identity withheld]',text)
        if n:print('Manual review of self-identification required',code,n)
        dest=root/(code+'.txt')
        if not dest.exists():
            with dest.open('xb') as fd:fd.write(blind.encode())
            dest.chmod(0o400)
        require(dest.read_bytes()==blind.encode(),'adjudication text changed')
        listing.append(','.join(map(str,[code,rec['id'],len(blind.splitlines()),len(blind.encode()),sha(blind.encode()),n])))
    data=('\n'.join(listing)+'\n').encode()
    file=root.parent/'index.csv'
    if file.exists():require(file.read_bytes()==data,'index changed')
    else:file.write_bytes(data)
    print('Blinded copies checked',len(mapping))
if __name__=='__main__':run()
