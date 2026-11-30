#!/usr/bin/env python3
"""AETHER-385-RS: offline fixed-anchor bytes + signed RFC6962 consistency; HOLD.

An expected digest is NOT proof its custodian was independent or its publication historic.
"""
import base64,hashlib,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"384"))
import signed_consistency as phase384

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "external_root_authenticated":False}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def require(x,code):
 if not x:raise ValueError(code)
def exact(x,keys,code):require(type(x) is dict and set(x)==set(keys),code)
def h64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def time_utc(x):
 require(isinstance(x,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",x) is not None,"UTC_FORMAT")
 try:return datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError("UTC_INVALID") from e
def checked_url(url):
 require(isinstance(url,str) and len(url)<=2048,"SOURCE_URL")
 try:p=urlsplit(url);port=p.port
 except ValueError as e:raise ValueError("SOURCE_URL") from e
 require(p.scheme=="https" and p.hostname and p.username is None and p.password is None
         and port in (None,443) and not p.query and not p.fragment and p.path.startswith("/"),"SOURCE_URL")
 require(re.fullmatch(r"[a-z][a-z0-9.-]*\.[a-z]{2,}",p.hostname) is not None
         and ".." not in p.hostname and not p.hostname.endswith((".local",".internal",".localhost")),"SOURCE_HOST")
 return url
def decode(s,limit):
 require(isinstance(s,str) and len(s)<=4*((limit+2)//3),"CAPTURE_SIZE")
 try:b=base64.b64decode(s,validate=True)
 except (ValueError,TypeError) as e:raise ValueError("CAPTURE_BASE64") from e
 require(len(b)<=limit and base64.b64encode(b).decode()==s,"CAPTURE_CANONICAL")
 return b

def verify(envelope,external_expected_sha):
 """Validate immutable candidate bytes; never promote external authority."""
 exact(envelope,{"schema","archive_capture","trust","trust_pin","old","new","consistency_proof","challenge_utc_claim"},"ENVELOPE_SCHEMA")
 require(envelope["schema"]=="AETHER-385/external-anchor-v1","ENVELOPE_VERSION")
 capture=envelope["archive_capture"]
 exact(capture,{"schema","source_url","archive_record_id","raw_base64",
               "raw_sha256","observed_utc_claim","transport_claim"},"CAPTURE_SCHEMA")
 require(capture["schema"]=="AETHER-385/raw-capture-v1","CAPTURE_VERSION")
 checked_url(capture["source_url"])
 require(isinstance(capture["archive_record_id"],str) and 8<=len(capture["archive_record_id"])<=128,"RECORD_ID")
 require(capture["transport_claim"] in ("OFFLINE_EXPORT","SYSTEM_CA_HTTPS_CLAIM"),"TRANSPORT_CLAIM")
 data=decode(capture["raw_base64"],65536)
 require(h64(external_expected_sha) and sha(data)==capture["raw_sha256"]==external_expected_sha,"EXTERNAL_ANCHOR_PIN_CHANGED")
 observed=time_utc(capture["observed_utc_claim"])
 try:anchor=json.loads(data)
 except (ValueError,UnicodeError) as e:raise ValueError("ANCHOR_JSON") from e
 require(canon(anchor)==data,"ANCHOR_NOT_CANONICAL")
 exact(anchor,{"schema","log_id","old_checkpoint_sha256","log_key_sha256",
              "public_record_id","published_utc_claim"},"ANCHOR_SCHEMA")
 require(anchor["schema"]=="AETHER-385/historical-record-v1","ANCHOR_VERSION")
 require(anchor["public_record_id"]==capture["archive_record_id"],"RECORD_ID_CONFLICT")
 pub=time_utc(anchor["published_utc_claim"]);challenge=time_utc(envelope["challenge_utc_claim"])
 require(pub<=observed and pub<challenge,"CLAIMED_PUBLICATION_ORDER")
 trust=envelope["trust"];old=envelope["old"]
 require(anchor["log_id"]==trust["log_id"]==old["log_id"],"LOG_ID_CONFLICT")
 require(anchor["old_checkpoint_sha256"]==sha(canon(old))==trust["old_checkpoint_sha256"],"OLD_ROOT_FORK")
 require(anchor["log_key_sha256"]==sha(trust["public_key_pem"].encode())==trust["key_sha256"],"LOG_KEY_FORK")
 checked=phase384.verify(trust,envelope["trust_pin"],old,envelope["new"],
                         envelope["consistency_proof"],envelope["challenge_utc_claim"])
 require(checked["signed_root_consistency_valid"] is True,"CONSISTENCY_REQUIRED")
 return {**HOLD,"classification":"CANDIDATE_ARCHIVE_AND_CONSISTENCY_HOLD",
         "fixed_candidate_bytes_match":True,"signed_succession_consistent":True,
         "reasons":["ARCHIVE_RECORD_PROVENANCE_NOT_AUTHENTICATED",
                    "EXTERNAL_EXPECTED_HASH_CUSTODY_UNVERIFIED",
                    "CAPTURE_TRANSPORT_AND_TIME_ARE_SELF_REPORTED"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
