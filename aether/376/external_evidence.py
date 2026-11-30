"""AETHER-376: offline external-evidence receipt reconciliation, always HOLD.
Caller-provided records are never independently authenticated history.
"""
import base64,hashlib,json,re
from datetime import datetime,timezone
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,'physical_qualification_percent':0,
'independent_custody_verified':False,'trusted_timestamp_verified':False,'historical_finality_verified':False}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha_bytes(v):return hashlib.sha256(v).hexdigest()
def sha(v):return sha_bytes(canonical(v))
def require(ok,why):
 if not ok:raise ValueError(why)
def exact(v,keys,why):require(isinstance(v,dict) and set(v)==set(keys),why)
def hex64(v):return isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) is not None
def time_utc(v):
 require(isinstance(v,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',v) is not None,'TIME_FORMAT')
 try:return datetime.strptime(v,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
 except ValueError as exc:raise ValueError('INVALID_CALENDAR_TIME') from exc
def strict_b64(v,bound):
 require(isinstance(v,str) and len(v)<=4*((bound+2)//3),'BODY_SIZE_BOUND')
 try:raw=base64.b64decode(v,validate=True)
 except (ValueError,TypeError) as exc:raise ValueError('INVALID_BASE64') from exc
 require(len(raw)<=bound and base64.b64encode(raw).decode('ascii')==v,'NONCANONICAL_OR_OVERSIZE')
 return raw
def verify(anchor,separately_pinned_anchor_sha,challenge,captures):
 exact(anchor,{'schema','checkpoint_sha256','log_key_sha256','challenge_sha256','archive_sources','max_bytes'},'ANCHOR_SCHEMA')
 require(anchor['schema']=='AETHER-376/external-anchor-v1' and hex64(separately_pinned_anchor_sha) and sha(anchor)==separately_pinned_anchor_sha,'ANCHOR_REPLACED')
 require(all(hex64(anchor[k]) for k in ('checkpoint_sha256','log_key_sha256','challenge_sha256')),'ANCHOR_DIGEST')
 require(type(anchor['max_bytes']) is int and 1<=anchor['max_bytes']<=65536,'CAPTURE_BOUND')
 sources=anchor['archive_sources']
 require(isinstance(sources,list) and len(sources)==3 and len(set(sources))==3 and all(isinstance(s,str) and re.fullmatch('[a-z][a-z0-9-]{2,31}',s) for s in sources),'SOURCE_ROSTER')
 exact(challenge,{'schema','event_utc_claim','checkpoint_sha256'},'CHALLENGE_SCHEMA')
 require(challenge['schema']=='AETHER-376/challenge-v1' and sha(challenge)==anchor['challenge_sha256'] and challenge['checkpoint_sha256']==anchor['checkpoint_sha256'],'CHALLENGE_BINDING')
 event=time_utc(challenge['event_utc_claim'])
 require(isinstance(captures,list) and len(captures)==3,'CAPTURE_COUNT')
 seen=set();matched=0
 for item in captures:
  exact(item,{'schema','source_id','url','body_b64','body_sha256','log_key_sha256','archived_utc_claim','retrieved_utc_claim','receipt_sha256','transport_claim'},'CAPTURE_SCHEMA')
  require(item['schema']=='AETHER-376/archive-capture-v1','CAPTURE_VERSION')
  source=item['source_id'];require(source in sources and source not in seen,'SOURCE_REUSED_OR_UNKNOWN');seen.add(source)
  url=item['url']
  require(isinstance(url,str) and len(url)<2049 and url.startswith('https://') and '@' not in url and '#' not in url and '?' not in url,'URL_POLICY')
  raw=strict_b64(item['body_b64'],anchor['max_bytes'])
  require(sha_bytes(raw)==item['body_sha256']==anchor['checkpoint_sha256'],'CHECKPOINT_BODY_MISMATCH')
  require(item['log_key_sha256']==anchor['log_key_sha256'],'LOG_KEY_FORK')
  require(hex64(item['receipt_sha256']),'RECEIPT_DIGEST_FORMAT')
  require(item['transport_claim'] in ('SYSTEM_CA_HTTPS','OFFLINE_EXPORTED'),'TRANSPORT_CLAIM')
  recorded=time_utc(item['archived_utc_claim']);retrieved=time_utc(item['retrieved_utc_claim'])
  require(recorded<event and recorded<=retrieved,'CLAIMED_TIME_ORDER');matched+=1
 return {**HOLD,'synthetic_body_agreement':matched==3,'matching_claimed_archive_sources':matched,
 'classification':'SELF_REPORTED_ARCHIVE_RECONCILED_HOLD',
 'reasons':['OUTSIDE_ANCHOR_CUSTODY_UNVERIFIED','ARCHIVED_TIMES_CALLER_SUPPLIED',
 'TRANSPORT_METADATA_NOT_ATTESTED','SOURCE_LABELS_NOT_BENEFICIAL_CONTROL']}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError) as exc:return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(exc)[:120]}
