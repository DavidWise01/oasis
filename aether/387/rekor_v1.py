"""AETHER-387: Rekor v1 public log response structural/cryptographic root validation.
All outcomes HOLD. Rekor response alone cannot bootstrap a trusted signature key.
"""
import base64,hashlib,json,re,urllib.error,urllib.request

ENDPOINT='https://rekor.sigstore.dev/api/v1/log'
MAX_BODY=16384
HOLD=dict(operational_authority='HOLD',physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False,
 independently_trusted_key_verified=False)
def need(test,reason):
 if not test:raise ValueError(reason)
def strict_base64(s,n):
 need(isinstance(s,str) and len(s)<=4*((n+2)//3),'BASE64_LIMIT')
 try:b=base64.b64decode(s,validate=True)
 except (ValueError,TypeError) as exc:raise ValueError('BASE64_INVALID') from exc
 need(len(b)==n and base64.b64encode(b).decode('ascii')==s,'BASE64_NONCANONICAL')
 return b
def parse_checkpoint(obj):
 need(type(obj) is dict and set(obj)=={'treeID','treeSize','rootHash','signedTreeHead'},'LOG_SCHEMA')
 tree_id=obj['treeID'];size=obj['treeSize'];root=obj['rootHash'];note=obj['signedTreeHead']
 need(isinstance(tree_id,str) and re.fullmatch(r'[1-9][0-9]{0,19}',tree_id),'TREE_ID')
 need(type(size) is int and 1<=size<=100000000000,'TREE_SIZE')
 need(isinstance(root,str) and re.fullmatch(r'[0-9a-f]{64}',root),'ROOT_HEX')
 need(isinstance(note,str) and len(note.encode('utf-8'))<=4096,'NOTE_BOUND')
 lines=note.split('\n')
 need(len(lines)>=5 and lines[0]=='rekor.sigstore.dev - '+tree_id,'NOTE_ORIGIN')
 need(lines[1]==str(size),'NOTE_TREE_SIZE')
 need(strict_base64(lines[2],32).hex()==root,'NOTE_ROOT_MISMATCH')
 need(lines[3]=='' and lines[4].startswith('— rekor.sigstore.dev '),'NOTE_SIGNATURE_LINE')
 signature_lines=[x for x in lines[4:] if x]
 need(len(signature_lines)>=1 and all(re.fullmatch(r'— rekor\.sigstore\.dev [A-Za-z0-9+/=]+',x) for x in signature_lines),'NOTE_SIGNATURE_SYNTAX')
 return {'tree_id':tree_id,'tree_size':size,'root_sha256':root,
  'note_sha256':hashlib.sha256(note.encode()).hexdigest(),
  'signature_claims_present':len(signature_lines)}
def verify_raw(raw,expected_body_sha256=None):
 need(isinstance(raw,bytes) and 1<=len(raw)<=MAX_BODY,'BODY_BOUND')
 sha=hashlib.sha256(raw).hexdigest()
 if expected_body_sha256 is not None:
  need(isinstance(expected_body_sha256,str) and re.fullmatch(r'[0-9a-f]{64}',expected_body_sha256) and sha==expected_body_sha256,'BODY_PIN_CHANGED')
 try:parsed=json.loads(raw)
 except (UnicodeError,ValueError) as exc:raise ValueError('JSON_INVALID') from exc
 need(type(parsed) is dict and set(parsed)=={'treeID','treeSize','rootHash','signedTreeHead','inactiveShards'},'RESPONSE_SCHEMA')
 current={k:parsed[k] for k in ('treeID','treeSize','rootHash','signedTreeHead')}
 result=parse_checkpoint(current)
 shards=parsed['inactiveShards']
 need(type(shards) is list and len(shards)<=32,'SHARD_COUNT')
 observed=set()
 for shard in shards:
  s=parse_checkpoint(shard)
  need(s['tree_id']!=result['tree_id'] and s['tree_id'] not in observed,'DUPLICATE_TREE_ID')
  observed.add(s['tree_id'])
 return {**HOLD,'classification':'REKOR_PUBLIC_RESPONSE_STRUCTURAL_HOLD',
 'source_url':ENDPOINT,'raw_response_sha256':sha,'raw_response_bytes':len(raw),
 'active_checkpoint':result,'inactive_shards':len(shards),
 'signed_note_cryptographically_verified':False,
 'reason':'TUF_DISTRIBUTED_TRUST_KEY_AND_HISTORICAL_TIME_NOT_VERIFIED'}
def acquire(transport=None):
 if transport is None:return {**HOLD,'classification':'NOT_ATTEMPTED_HOLD','source_url':ENDPOINT}
 try:return verify_raw(transport())
 except (OSError,ValueError,TypeError,urllib.error.URLError) as exc:
  return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(exc)[:120]}
def live_fetch():
 """Explicit opt-in hardcoded HTTPS endpoint; refuses redirects and compression."""
 class RejectRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,request,fp,code,message,headers,newurl):raise ValueError('REDIRECT_DENIED')
 opener=urllib.request.build_opener(RejectRedirect())
 req=urllib.request.Request(ENDPOINT,headers={'Accept-Encoding':'identity','User-Agent':'AETHER-387-RS/1'},method='GET')
 with opener.open(req,timeout=10) as resp:
  need(resp.status==200,'HTTP_STATUS')
  need(resp.headers.get('Content-Encoding','identity').lower() in ('','identity'),'CONTENT_ENCODING')
  raw=resp.read(MAX_BODY+1)
 need(len(raw)<=MAX_BODY,'BODY_BOUND')
 return raw
def assess(raw,expected_body_sha256=None):
 try:return verify_raw(raw,expected_body_sha256)
 except (ValueError,TypeError,KeyError) as exc:
  return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(exc)[:120]}
