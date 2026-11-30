#!/usr/bin/env python3
"""AETHER-370-RS: bounded HTTPS evidence-byte acquisition. Always HOLD."""
import base64,hashlib,json,re,socket,ssl,urllib.request,urllib.error,urllib.parse
from datetime import datetime,timezone
LIMIT=65536
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,'physical_qualification_percent':0,'independent_custody_verified':False,'trusted_timestamp_verified':False,'historical_finality_verified':False}
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def require(x,error):
 if not x:raise ValueError(error)
def h64(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def validate_plan(plan,pin):
 require(isinstance(plan,dict) and set(plan)=={'schema','source_id','url','host','expected_body_sha256','max_bytes','timeout_seconds','source_key_sha256'},'PLAN_SCHEMA')
 require(plan['schema']=='AETHER-370/acquisition-plan-v1' and h64(pin) and digest(canonical(plan))==pin,'PLAN_PIN_CHANGED')
 url=plan['url'];require(isinstance(url,str) and len(url)<=2048,'URL_INVALID')
 try:
  parsed=urllib.parse.urlsplit(url);port=parsed.port
 except ValueError as e:raise ValueError('URL_INVALID') from e
 require(parsed.scheme=='https' and parsed.username is None and parsed.password is None and port in (None,443) and not parsed.fragment and parsed.hostname and parsed.path.startswith('/'),'URL_POLICY')
 host=plan['host']
 require(isinstance(host,str) and re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?',host) and '.' in host and not host.endswith('.'),'HOST_POLICY')
 require(parsed.hostname==host and not re.fullmatch('[0-9.]+',host),'HOST_MISMATCH')
 require(isinstance(plan['source_id'],str) and re.fullmatch('[a-z][a-z0-9-]{2,31}',plan['source_id']),'SOURCE_ID')
 require(h64(plan['expected_body_sha256']) and h64(plan['source_key_sha256']),'DIGEST_POLICY')
 require(type(plan['max_bytes']) is int and 1<=plan['max_bytes']<=LIMIT,'BYTE_BOUND')
 require(type(plan['timeout_seconds']) is int and 1<=plan['timeout_seconds']<=15,'TIMEOUT_BOUND')
 return url
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):raise ValueError('REDIRECT_REJECTED')
def https_transport(url,max_bytes,timeout):
 opener=urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()),NoRedirect())
 req=urllib.request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'AETHER-370-RS/1.0'},method='GET')
 with opener.open(req,timeout=timeout) as resp:return resp.status,dict(resp.headers.items()),resp.read(max_bytes+1)
def error_class(exc):
 if isinstance(exc,(TimeoutError,socket.timeout)):return 'REMOTE_UNAVAILABLE','TIMEOUT'
 if isinstance(exc,urllib.error.HTTPError):return 'INVALID','HTTP_STATUS'
 if isinstance(exc,(ssl.SSLError,ssl.CertificateError)):return 'INVALID','TLS_FAILURE'
 if isinstance(exc,urllib.error.URLError):return 'REMOTE_UNAVAILABLE','NETWORK_FAILURE'
 if isinstance(exc,OSError):return 'REMOTE_UNAVAILABLE','TRANSPORT_FAILURE'
 if isinstance(exc,ValueError):return 'INVALID',str(exc)[:80]
 return 'INVALID','UNEXPECTED_TRANSPORT_ERROR'
def capture(plan,pin,transport=https_transport,clock=None):
 url=validate_plan(plan,pin)
 record={**HOLD,'schema':'AETHER-370/capture-v1','source_id':plan['source_id'],'url':url,
 'source_key_sha256':plan['source_key_sha256'],'status':'REMOTE_UNAVAILABLE','error_code':None,
 'http_status':None,'content_sha256':None,'body_b64':None,'retrieved_utc_claim':None,
 'transport_tls_policy':'SYSTEM_CA_HTTPS' if transport is https_transport else 'INJECTED_TRANSPORT'}
 try:
  status,headers,data=transport(url,plan['max_bytes'],plan['timeout_seconds'])
  require(type(status) is int and status==200,'HTTP_STATUS')
  require(isinstance(headers,dict),'HEADER_FORMAT')
  require(isinstance(data,bytes),'BODY_FORMAT')
  encoding=next((str(v).lower().strip() for k,v in headers.items() if str(k).lower()=='content-encoding'),'identity')
  require(encoding in ('','identity'),'ENCODING_REJECTED')
  require(len(data)<=plan['max_bytes'],'BODY_OVERFLOW')
  measured=digest(data);require(measured==plan['expected_body_sha256'],'BODY_PIN_MISMATCH')
  now=clock() if clock else datetime.now(timezone.utc)
  require(isinstance(now,datetime) and now.tzinfo is not None,'CLOCK_INVALID')
  record.update(status='PRESENT',error_code=None,http_status=200,content_sha256=measured,
   body_b64=base64.b64encode(data).decode('ascii'),
   retrieved_utc_claim=now.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
 except Exception as exc:
  state,code=error_class(exc);record.update(status=state,error_code=code)
 return record
def validate_capture(plan,pin,record):
 validate_plan(plan,pin)
 require(isinstance(record,dict) and set(record)==set(HOLD)|{'schema','source_id','url','source_key_sha256','status','error_code','http_status','content_sha256','body_b64','retrieved_utc_claim','transport_tls_policy'},'CAPTURE_SCHEMA')
 require(all(record[k]==HOLD[k] for k in HOLD),'HOLD_CHANGED')
 require(record['schema']=='AETHER-370/capture-v1' and record['source_id']==plan['source_id'] and record['url']==plan['url'] and record['source_key_sha256']==plan['source_key_sha256'],'CAPTURE_BINDING')
 if record['status']=='PRESENT':
  require(record['error_code'] is None and record['http_status']==200 and h64(record['content_sha256']) and isinstance(record['body_b64'],str) and isinstance(record['retrieved_utc_claim'],str),'PRESENT_SCHEMA')
  try:body=base64.b64decode(record['body_b64'],validate=True)
  except (ValueError,TypeError) as exc:raise ValueError('BASE64_INVALID') from exc
  require(len(body)<=plan['max_bytes'] and digest(body)==record['content_sha256']==plan['expected_body_sha256'],'CAPTURE_HASH_MISMATCH')
 else:
  require(record['status'] in ('REMOTE_UNAVAILABLE','INVALID') and isinstance(record['error_code'],str) and all(record[k] is None for k in ('http_status','content_sha256','body_b64','retrieved_utc_claim')),'FAILURE_SCHEMA')
 return {**HOLD,'classification':'OFFLINE_CAPTURE_CONSISTENT_HOLD','capture_status':record['status'],'transport_provenance_authenticated':False}
