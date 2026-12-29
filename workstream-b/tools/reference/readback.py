"""Read the visible record in isolation, independent of the private exporter."""
import csv, io, json, hashlib, re
from collections import defaultdict
from pathlib import Path
COLUMNS=dict(events='t_s,event,error_s',series='t_s,source,metric,value',
    intervals='role,start_s,end_s,bytes,bps',totals='role,start_s,duration_s,bytes,bps,datagrams,lost_datagrams,loss_pct,jitter_ms',
    gaps='source,metric,start_s,end_s,reason')
def sha(blob):
    return hashlib.sha256(blob).hexdigest()
def decode(blob):
    assert blob.endswith(b'\n') and b'\r' not in blob
    lines=blob.decode('utf-8').splitlines()
    assert lines[0]=='context'
    d=dict(context=json.loads(lines[1]))
    assert set(d['context'])==set('id duration_s path direction codec packetization_ms capacity_kbps capacity_readback datagram_B clock_error_s definitions limitations'.split())
    pos=2
    for name,header in COLUMNS.items():
        assert lines[pos:pos+2]==[name,header]
        end=pos+2
        while end<len(lines) and lines[end] not in COLUMNS: end+=1
        table=list(csv.DictReader(lines[pos+1:end]))
        assert all(None not in r and None not in r.values() for r in table)
        d[name]=table
        pos=end
    assert pos==len(lines)
    return d

def index(d):
    data=defaultdict(list)
    for row in d['series']:
        data[(row['source'],row['metric'])].append((float(row['t_s']),float(row['value'])))
    for k,v in data.items():
        assert v==sorted(v) and len({t for t,y in v})==len(v)
    return data

def scan(blob):
    text=blob.decode('utf8')
    blocked=r'(?i)MM[-_]0[123]|\b(?:sol|luna|mistral|GPT|THKI|grade|score|rubric|reference|diagnosis|congestion|degradation|baseline|recovery|ground.truth|pilot|prefix20|asterisk|sip-c|CML|R[12]-IOL|desktop-0|opencode|password|token|cookie|secret)\b|(?:\d{1,3}\.){3}\d{1,3}|(?:/home/|/tmp/)|https?://|\b1[67]\d{8}\b'
    hit=re.search(blocked,text)
    assert hit is None,hit.group() if hit else ''
    d=decode(blob)
    assert d['context']['id'] in ['B9N','Q2F','K7D']
    assert all(r['source'] in ['RA','RC','TX','RX','C','PBX','collector'] for r in d['series']+d['gaps'])
    assert all(0<=float(r['t_s'])<195 for r in d['series'])
    assert all(r['role'] in ['TX','RX'] for r in d['intervals']+d['totals'])
    return d
