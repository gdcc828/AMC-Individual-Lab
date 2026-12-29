import os, json, ssl, http.client, datetime, pathlib, hashlib, sys
from pathlib import Path
IDS={'S':'openai-gpt-5.6-sol','L':'openai-gpt-5.6-luna','M':'mistralai-mistral-small-4-119b-2603','O':'openai-gpt-oss-120b'}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def write(f,obj):
    with Path(f).open('xb') as fd:fd.write(obj if isinstance(obj,bytes) else (json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode())
def safe(headers):
    return {k.lower():v for k,v in headers if k.lower() in ('content-type','retry-after','date','request-id','x-request-id','x-correlation-id','x-model','x-deployment') or 'ratelimit' in k.lower() or 'rate-limit' in k.lower() or 'quota' in k.lower()}
def catalog():
    c=http.client.HTTPSConnection(os.environ['AMC_PROVIDER_HOST'],timeout=15)
    c.request('GET','/api/v1/models',headers={'Authorization':'Bearer '+os.environ['THKI_API_KEY']})
    r=c.getresponse()
    body=r.read()
    c.close()
    print('Catalogue',r.status,safe(r.getheaders()))
    if r.status!=200: raise SystemExit(2)
    raw=json.loads(body)
    data=raw['data']
    keys={'id','created','owned_by','object','context_length','max_input_tokens','max_output_tokens','max_tokens','capabilities','supported_parameters','context_window'}
    result=dict(checked=now(),endpoint='https://' + os.environ["AMC_PROVIDER_HOST"] + '/api/v1/models',http=r.status,headers=safe(r.getheaders()),total=len(data),body_sha256=sha(body),
                selected={a:[{k:v for k,v in d.items() if k in keys} for d in data if d['id']==i] for a,i in IDS.items()})
    print(json.dumps(result,indent=2))
    write('private/readiness/catalogue.json',result)
if __name__=='__main__':catalog()
