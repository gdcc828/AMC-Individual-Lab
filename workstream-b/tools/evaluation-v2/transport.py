"""One chat completion per invocation. No SDK, browser, tools or prompt augmentation."""
from pathlib import Path
import http.client, datetime, time, signal, sys, os, json, ssl, platform, hashlib, re, socket
from catalogue import IDS,sha,write,now,safe

PROXY=Path(__file__).resolve().parents[3]/'transport/thki_proxy.py'
ROUTES={'thki_proxy':'http://127.0.0.1:8765/v1/chat/completions','thki':'https://' + os.environ["AMC_PROVIDER_HOST"] + '/api/v1/chat/completions'}
def profile(a):
    direct=a=='M'
    req={'model':IDS[a],'stream':False}
    upstream=req.copy()
    route='thki' if direct else 'thki_proxy'
    return dict(alias=a,route=route,url=ROUTES[route],upstream=ROUTES['thki'],client_options=req,
                wire_options=upstream,connect_s=15,wall_s=180,redirects_client=False,implicit_retries_client=0,
                message_roles=['user'],tools=[],client='Python http.client '+platform.python_version())
def request(a,content):
    text=content.decode('utf-8')
    data={**profile(a)['client_options'],'messages':[{'role':'user','content':text}]}
    wire=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    assert json.loads(wire)['messages']==[{'role':'user','content':text}]
    return wire

def status(code,raw,err):
    try: obj=json.loads(raw)
    except Exception: obj={}
    if not isinstance(obj,dict):obj={}
    choices=obj.get('choices') or []
    choice=choices[0] if choices and isinstance(choices[0],dict) else {}
    msg=choice.get('message') or {}
    text=msg.get('content')
    tool=bool(msg.get('tool_calls') or msg.get('function_call') or choice.get('finish_reason') in ('tool_calls','function_call'))
    finish=choice.get('finish_reason')
    fields=dict(response_id=obj.get('id'),returned_model=obj.get('model'),fingerprint=obj.get('system_fingerprint'),
                usage=obj.get('usage'),finish=finish,tool_request=tool,choices=len(choices),
                terminal_text_sha256=sha(text.encode()) if isinstance(text,str) else None)
    if code==429 or ((code!=200 or obj.get('error')) and re.search(rb'quota|rate.limit|too many requests|nachrichtenlimit',raw,re.I)):
        disposition='quota_hold'
    elif err in ['TimeoutError','ConnectionResetError','RemoteDisconnected','IncompleteRead','BrokenPipeError','ConnectionAbortedError'] or (code and 500<=code<600):
        disposition='transport'
    elif err or code!=200 or obj.get('error') or len(choices)!=1:
        disposition='configuration_hold'
    elif tool or not isinstance(text,str) or not text.strip() or finish=='length':
        disposition='model_failure'
    elif msg.get('role')!='assistant' or finish!='stop':
        disposition='unidentified_hold'
    else:
        disposition='accepted'
    return dict(**fields,disposition=disposition),text

def deadline(*args):
    raise TimeoutError('wall deadline')
def send(a,content,dest,label,identity=None):
    if not __debug__: raise RuntimeError('Assertions required')
    assert a in IDS and os.environ.get('THKI_API_KEY')
    wire=request(a,content)
    dest.mkdir(mode=0o700,parents=True,exist_ok=False)
    write(dest/'request.json',wire)
    start=dict(label=label,utc=now(),profile=profile(a),request_sha256=sha(wire),message_sha256=sha(content),
               python_file_sha256=sha(Path(__file__).read_bytes()),proxy_file_sha256=sha(PROXY.read_bytes()) if a!='M' else None)
    write(dest/'start.json',start)
    headers={'Content-Type':'application/json','Accept':'application/json','Connection':'close','Accept-Encoding':'identity'}
    if a=='M':
        headers['Authorization']='Bearer '+os.environ['THKI_API_KEY']
        c=http.client.HTTPSConnection(os.environ['AMC_PROVIDER_HOST'],timeout=15,context=ssl.create_default_context())
        path='/api/v1/chat/completions'
    else:
        c=http.client.HTTPConnection('127.0.0.1',8765,timeout=15)
        path='/v1/chat/completions'
    signal.signal(signal.SIGALRM,deadline)
    t=time.monotonic()
    code=None; response_headers={}; error=None; phase='connect'; data=bytearray()
    try:
        signal.setitimer(signal.ITIMER_REAL,15)
        c.connect()
        c.sock.settimeout(180-(time.monotonic()-t))
        signal.setitimer(signal.ITIMER_REAL,180-(time.monotonic()-t))
        phase='dispatch'
        c.request('POST',path,body=wire,headers=headers)
        phase='headers'
        resp=c.getresponse()
        code=resp.status
        response_headers=safe(resp.getheaders())
        phase='response'
        while chunk:=resp.read1(65536):
            data.extend(chunk)
        if resp.length not in (0,None):
            raise http.client.IncompleteRead(b'')
        phase='complete'
    except BaseException as exc:
        error=type(exc).__name__
        if isinstance(exc,http.client.IncompleteRead):data.extend(exc.partial)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        elapsed=time.monotonic()-t
        c.close()
    raw=bytes(data)
    if os.environ['THKI_API_KEY'].encode() in raw:raise RuntimeError('credential echo detected')
    write(dest/'response.bin',raw)
    result,text=status(code,raw,error)
    if identity and result['disposition'] in ('accepted','model_failure') and not re.fullmatch(identity,result['returned_model'] or '',re.I):
        result['disposition']='identity_hold'
    if isinstance(text,str):write(dest/'terminal.txt',text.encode())
    result.update(http=code,headers=response_headers,utc=now(),elapsed_s=elapsed,phase=phase,error=error,
        response_bytes=len(raw),response_sha256=sha(raw),start_sha256=sha((dest/'start.json').read_bytes()))
    write(dest/'outcome.json',result)
    sums=''.join(sha(f.read_bytes())+'  '+f.name+'\n' for f in sorted(dest.iterdir()))
    write(dest/'SHA256SUMS',sums.encode())
    for f in dest.iterdir():f.chmod(0o400)
    dest.chmod(0o500)
    print(label,code,result['disposition'],result['returned_model'],round(elapsed,2),result['finish'],result['usage'],flush=True)
    return result
