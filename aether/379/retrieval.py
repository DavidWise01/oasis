"""AETHER-379: read-only HTTPS evidence acquisition. All outcomes HOLD."""
import base64,hashlib,ipaddress,json,re,socket,ssl,urllib.request,urllib.error,urllib.parse
from datetime import datetime,timezone
HOLD=dict(operational_authority='HOLD',physical_act_allowed=False,physical_qualification_percent=0,independent_custody_verified=False,trusted_timestamp_verified=False,historical_finality_verified=False,provider_control_verified=False)
CAP=65536
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
def need(b,s):
 if not b:raise ValueError(s)
def exact(x,keys,s):need(isinstance(x,dict) and set(x)==set(keys),s)
def h64(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def safe_target(url):
 need(isinstance(url,str) and len(url)<=2048,'URL_FORMAT')
 try:p=urllib.parse.urlsplit(url);port=p.port
 except ValueError as ex:raise ValueError('URL_FORMAT') from ex
 need(p.scheme=='https' and p.hostname and port in (None,443) and p.username is None and p.password is None and not p.fragment and not p.query and p.path.startswith('/'),'HTTPS_TARGET_POLICY')
 host=p.hostname
 need(re.fullmatch(r'[a-z0-9]+(?:[.-][a-z0-9]+)+',host) is not None and not host.endswith('.') and '..' not in host,'HOST_POLICY')
 try:ipaddress.ip_address(host)
 except ValueError:pass
 else:raise ValueError('IP_LITERAL_REJECTED')
 need(host not in ('localhost','localhost.localdomain') and not host.endswith(('.local','.internal','.localhost','.test')),'LOCAL_HOST_REJECTED')
 return host
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):raise ValueError('REDIRECT_REJECTED')
def https_fetch(url,limit,timeout):
 """Opt-in only. DNS/proxies are NOT pinned: not a hardened SSRF-safe transport."""
 op=urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()),NoRedirect())
 req=urllib.request.Request(url,method='GET',headers={'Accept-Encoding':'identity','User-Agent':'AETHER-379-RS/1'})
 with op.open(req,timeout=timeout) as r:return r.status,dict(r.headers.items()),r.read(limit+1)
def plan_check(plan,pin):
 exact(plan,{'schema','source_id','url','body_sha256','anchor_sha256','max_bytes','timeout_seconds'},'PLAN_SCHEMA')
 need(plan['schema']=='AETHER-379/retrieval-v1' and h64(pin) and digest(canonical(plan))==pin,'PLAN_PIN_CHANGED')
 safe_target(plan['url'])
 need(isinstance(plan['source_id'],str) and re.fullmatch('[a-z][a-z0-9-]{2,31}',plan['source_id']),'SOURCE_ID')
 need(h64(plan['body_sha256']) and h64(plan['anchor_sha256']),'HASH_FORMAT')
 need(type(plan['max_bytes']) is int and 1<=plan['max_bytes']<=CAP,'BYTE_LIMIT')
 need(type(plan['timeout_seconds']) is int and 1<=plan['timeout_seconds']<=15,'TIMEOUT_LIMIT')
def capture(plan,pin,fetcher=None,clock=None):
 plan_check(plan,pin)
 out={**HOLD,'schema':'AETHER-379/capture-v1','source_id':plan['source_id'],'url':plan['url'],'status':'REMOTE_UNAVAILABLE','error':'NOT_ATTEMPTED','body_b64':None,'body_sha256':None,'observed_utc_claim':None,'transport':'NOT_ATTEMPTED'}
 if fetcher is None:return out
 try:
  status,headers,body=fetcher(plan['url'],plan['max_bytes'],plan['timeout_seconds'])
  need(type(status) is int and status==200,'HTTP_STATUS')
  need(isinstance(headers,dict) and isinstance(body,bytes),'RESPONSE_TYPE')
  enc=next((str(v).strip().lower() for k,v in headers.items() if str(k).lower()=='content-encoding'),'identity')
  need(enc in ('','identity'),'ENCODING_REJECTED')
  need(len(body)<=plan['max_bytes'],'BODY_OVERFLOW')
  need(digest(body)==plan['body_sha256'],'BODY_PIN_MISMATCH')
  now=clock() if clock else datetime.now(timezone.utc)
  need(isinstance(now,datetime) and now.tzinfo is not None,'CLOCK_INVALID')
  out.update(status='PRESENT',error=None,body_b64=base64.b64encode(body).decode(),body_sha256=digest(body),observed_utc_claim=now.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),transport='SYSTEM_CA_HTTPS' if fetcher is https_fetch else 'TEST_INJECTED')
 except (ValueError,urllib.error.URLError,OSError,TypeError) as ex:
  out.update(status='INVALID' if isinstance(ex,ValueError) else 'REMOTE_UNAVAILABLE',error=str(ex)[:100],transport='FAILED')
 return out
def reconcile(plan,pin,record,anchor):
 plan_check(plan,pin)
 exact(anchor,{'schema','anchor_sha256','issuer_claim'},'ANCHOR_SCHEMA')
 need(anchor['schema']=='AETHER-379/anchor-claim-v1' and anchor['anchor_sha256']==plan['anchor_sha256'] and isinstance(anchor['issuer_claim'],str) and len(anchor['issuer_claim'])>=4,'ANCHOR_CLAIM_MISMATCH')
 exact(record,set(HOLD)|{'schema','source_id','url','status','error','body_b64','body_sha256','observed_utc_claim','transport'},'RECORD_SCHEMA')
 need(all(record[k]==HOLD[k] for k in HOLD),'HOLD_CHANGED')
 need(record['schema']=='AETHER-379/capture-v1' and record['source_id']==plan['source_id'] and record['url']==plan['url'],'RECORD_BINDING')
 if record['status']!='PRESENT':
  need(record['status'] in ('INVALID','REMOTE_UNAVAILABLE') and record['body_b64'] is None and record['body_sha256'] is None and record['observed_utc_claim'] is None and isinstance(record['error'],str),'FAILURE_SCHEMA')
  return {**HOLD,'classification':'CAPTURE_UNAVAILABLE_HOLD'}
 need(record['error'] is None and record['transport'] in ('TEST_INJECTED','SYSTEM_CA_HTTPS'),'CAPTURE_STATUS')
 try:raw=base64.b64decode(record['body_b64'],validate=True)
 except (ValueError,TypeError) as ex:raise ValueError('BASE64_INVALID') from ex
 need(len(raw)<=plan['max_bytes'] and base64.b64encode(raw).decode()==record['body_b64'] and digest(raw)==record['body_sha256']==plan['body_sha256'],'CAPTURE_HASH_MISMATCH')
 need(isinstance(record['observed_utc_claim'],str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',record['observed_utc_claim']) is not None,'TIME_FORMAT')
 return {**HOLD,'classification':'EXACT_CAPTURE_MATCH_HOLD','capture_bytes_verified_against_supplied_pin':True,'reasons':['ANCHOR_ISSUER_NOT_AUTHENTICATED','OBSERVED_TIME_NOT_TRUSTED','REMOTE_PROVENANCE_INDEPENDENCE_NOT_ESTABLISHED']}
def assess(*args):
 try:return reconcile(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as ex:return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(ex)[:120]}
