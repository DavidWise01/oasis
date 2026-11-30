#!/usr/bin/env python3
"""AETHER-381-RS: reproducible public log checkpoint acquisition and custody quarantine."""
import base64,hashlib,json,re,ssl,urllib.request,urllib.error
from datetime import datetime,timezone
from urllib.parse import urlsplit

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
"physical_qualification_percent":0,"independent_custody_verified":False,
"trusted_timestamp_verified":False,"historical_finality_verified":False,
"external_root_authenticated":False}
MAX_BYTES=65536
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def digest(v):return hashlib.sha256(v).hexdigest()
def h64(v):return isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) is not None
def require(ok,error):
 if not ok:raise ValueError(error)
def exact(v,keys,error):require(isinstance(v,dict) and set(v)==set(keys),error)
def utc(v):
 require(isinstance(v,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",v) is not None,"UTC_FORMAT")
 try:return datetime.strptime(v,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError("UTC_INVALID") from e
def host(url):
 require(isinstance(url,str) and len(url)<=2048,"URL_FORMAT")
 try:p=urlsplit(url);port=p.port
 except ValueError as e:raise ValueError("URL_FORMAT") from e
 require(p.scheme=="https" and p.hostname and p.username is None and p.password is None
 and port in (None,443) and not p.fragment and not p.query and p.path.startswith("/"),"URL_POLICY")
 name=p.hostname
 require(re.fullmatch(r"[a-z][a-z0-9.-]*\.[a-z]{2,}",name) is not None
 and ".." not in name and not name.endswith((".local",".internal",".localhost",".test")),"HOST_POLICY")
 return name
def validate_plan(plan,pin):
 exact(plan,{"schema","source_id","url","checkpoint_sha256","root_publication_sha256",
 "event_utc_claim","max_bytes","timeout_seconds"},"PLAN_SCHEMA")
 require(plan["schema"]=="AETHER-381/acquisition-plan-v1" and h64(pin) and digest(canonical(plan))==pin,"PLAN_PIN_CHANGED")
 host(plan["url"])
 require(isinstance(plan["source_id"],str) and re.fullmatch("[a-z][a-z0-9-]{2,31}",plan["source_id"]),"SOURCE_ID")
 require(h64(plan["checkpoint_sha256"]) and h64(plan["root_publication_sha256"]),"HASH_FORMAT")
 utc(plan["event_utc_claim"])
 require(type(plan["max_bytes"]) is int and 1<=plan["max_bytes"]<=MAX_BYTES,"SIZE_BOUND")
 require(type(plan["timeout_seconds"]) is int and 1<=plan["timeout_seconds"]<=15,"TIMEOUT_BOUND")
class DenyRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):raise ValueError("REDIRECT_DENIED")
def public_https(url,max_bytes,timeout_seconds):
 """Explicit opt in only. NOT an SSRF-hardened transport: no DNS or proxy pinning."""
 opener=urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()),DenyRedirect())
 req=urllib.request.Request(url,method="GET",headers={"Accept-Encoding":"identity","User-Agent":"AETHER-381/1"})
 with opener.open(req,timeout=timeout_seconds) as r:return r.status,dict(r.headers.items()),r.read(max_bytes+1)
def acquire(plan,pin,transport=None,clock=None):
 validate_plan(plan,pin)
 result={**HOLD,"schema":"AETHER-381/capture-v1","source_id":plan["source_id"],
 "url":plan["url"],"status":"NOT_ATTEMPTED","error":None,
 "raw_base64":None,"raw_sha256":None,"observed_utc_claim":None,"transport":"NONE"}
 if transport is None:return result
 try:
  status,headers,raw=transport(plan["url"],plan["max_bytes"],plan["timeout_seconds"])
  require(type(status) is int and status==200,"HTTP_STATUS")
  require(isinstance(headers,dict) and isinstance(raw,bytes),"RESPONSE_FORMAT")
  encoding=next((str(v).lower().strip() for k,v in headers.items() if str(k).lower()=="content-encoding"),"identity")
  require(encoding in ("","identity"),"CONTENT_ENCODING")
  require(len(raw)<=plan["max_bytes"],"CAPTURE_OVERFLOW")
  require(digest(raw)==plan["checkpoint_sha256"],"CHECKPOINT_HASH_MISMATCH")
  instant=clock() if clock is not None else datetime.now(timezone.utc)
  require(isinstance(instant,datetime) and instant.tzinfo is not None,"CLOCK_INVALID")
  result.update(status="PRESENT",raw_base64=base64.b64encode(raw).decode(),
   raw_sha256=digest(raw),observed_utc_claim=instant.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
   transport="SYSTEM_CA_HTTPS" if transport is public_https else "INJECTED")
 except (ValueError,TypeError,urllib.error.URLError,OSError) as e:
  result.update(status="INVALID",error=str(e)[:100],transport="FAILED")
 return result
def verify(plan,pin,capture,publication,independent_anchor_sha):
 validate_plan(plan,pin)
 exact(capture,set(HOLD)|{"schema","source_id","url","status","error","raw_base64",
 "raw_sha256","observed_utc_claim","transport"},"CAPTURE_SCHEMA")
 require(all(capture[k]==HOLD[k] for k in HOLD),"CAPTURE_AUTHORITY_CHANGED")
 require(capture["schema"]=="AETHER-381/capture-v1" and capture["source_id"]==plan["source_id"]
 and capture["url"]==plan["url"],"CAPTURE_IDENTITY")
 require(capture["status"]=="PRESENT" and capture["error"] is None,"CAPTURE_NOT_PRESENT")
 require(capture["transport"] in ("SYSTEM_CA_HTTPS","INJECTED"),"TRANSPORT_LABEL")
 require(isinstance(capture["raw_base64"],str) and len(capture["raw_base64"])<=4*((plan["max_bytes"]+2)//3),"BASE64_BOUND")
 try:raw=base64.b64decode(capture["raw_base64"],validate=True)
 except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
 require(len(raw)<=plan["max_bytes"] and base64.b64encode(raw).decode()==capture["raw_base64"]
 and digest(raw)==capture["raw_sha256"]==plan["checkpoint_sha256"],"RAW_CAPTURE_CHANGED")
 observed=utc(capture["observed_utc_claim"])
 exact(publication,{"schema","source_id","checkpoint_sha256","published_utc_claim",
 "public_record_id","archive_operator_claim"},"PUBLICATION_SCHEMA")
 require(publication["schema"]=="AETHER-381/publication-claim-v1" and publication["source_id"]==plan["source_id"]
 and publication["checkpoint_sha256"]==plan["checkpoint_sha256"],"PUBLICATION_BINDING")
 require(isinstance(publication["public_record_id"],str) and len(publication["public_record_id"])>=6
 and isinstance(publication["archive_operator_claim"],str) and len(publication["archive_operator_claim"])>=4,"PUBLICATION_CLAIM")
 require(h64(independent_anchor_sha) and digest(canonical(publication))==independent_anchor_sha
 and independent_anchor_sha==plan["root_publication_sha256"],"PUBLICATION_PIN_CHANGED")
 published=utc(publication["published_utc_claim"])
 require(published<utc(plan["event_utc_claim"]) and published<=observed,"PUBLICATION_TIME_ORDER")
 return {**HOLD,"classification":"CAPTURE_AND_PUBLICATION_CLAIM_MATCH_HOLD",
 "captured_bytes_match_supplied_hash":True,"publication_claim_matches_supplied_pin":True,
 "reasons":["PUBLICATION_ID_AND_TIMESTAMP_CALLER_SUPPLIED",
 "OUTSIDE_ANCHOR_CUSTODY_NOT_ESTABLISHED","SOURCE_CONTROL_NOT_AUTHENTICATED"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
