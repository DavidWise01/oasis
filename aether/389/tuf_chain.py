"""AETHER-389: offline top-level TUF evidence admission. NO network or delegated roles.
A separately pinned bootstrap root is mandatory; correct metadata != independent custody.
"""
import base64, hashlib, json, re
from datetime import datetime, timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

HOLD = dict(operational_authority='HOLD',physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False,
 independently_trusted_key_verified=False)
MAX=131072

def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def need(v,why):
 if not v:raise ValueError(why)
def exact(v,keys,why):need(type(v) is dict and set(v)==set(keys),why)
def dt(v):
 need(isinstance(v,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',v),'DATE_FORMAT')
 try:return datetime.strptime(v,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError('INVALID_DATE') from e

def parse(raw,kind,now):
 need(type(raw) is bytes and 1<=len(raw)<=MAX,'METADATA_BOUND')
 try:m=json.loads(raw)
 except (ValueError,UnicodeError) as e:raise ValueError('JSON_INVALID') from e
 exact(m,{'signed','signatures'},'ENVELOPE_SCHEMA')
 signed=m['signed'];need(type(signed) is dict and signed.get('_type')==kind,'ROLE_TYPE')
 need(type(signed.get('version')) is int and signed['version']>=1,'VERSION_INVALID')
 need(dt(signed.get('expires'))>now,'ROLE_EXPIRED')
 need(type(m['signatures']) is list and len(m['signatures'])<=32,'SIGNATURE_COUNT')
 return m

def signatures(m,root,role):
 keys=root['keys'];assigned=root['roles'][role]
 need(type(assigned['threshold']) is int and 1<=assigned['threshold']<=len(assigned['keyids']),'THRESHOLD')
 seen=set()
 for signature in m['signatures']:
  exact(signature,{'keyid','sig'},'SIGNATURE_SCHEMA')
  keyid=signature['keyid']
  if keyid not in assigned['keyids'] or keyid in seen:continue
  key=keys.get(keyid)
  need(type(key) is dict and key.get('keytype')=='ed25519' and key.get('scheme')=='ed25519','KEY_TYPE')
  try:
   rawkey=bytes.fromhex(key['keyval']['public']);sig=bytes.fromhex(signature['sig'])
   need(len(rawkey)==32 and len(sig)==64,'KEY_LENGTH')
   Ed25519PublicKey.from_public_bytes(rawkey).verify(sig,canon(m['signed']))
  except (ValueError,KeyError,InvalidSignature) as e:continue
  seen.add(keyid)
 need(len(seen)>=assigned['threshold'],'SIGNATURE_THRESHOLD')

def relation(metadata,filename,raw):
 info=metadata['meta'][filename]
 need(type(info) is dict and type(info.get('version')) is int and info['version']>=1,'META_VERSION')
 if 'length' in info:need(type(info['length']) is int and len(raw)==info['length'],'LENGTH_MISMATCH')
 if 'hashes' in info:need(info['hashes'].get('sha256')==sha(raw),'HASH_MISMATCH')
 return info['version']

def verify(evidence,pinned_root_hash,now_utc,minimum_versions):
 exact(evidence,{'root','timestamp','snapshot','targets','trusted_root_target'},'EVIDENCE_SCHEMA')
 need(type(minimum_versions) is dict and set(minimum_versions)=={'root','timestamp','snapshot','targets'} and all(type(v) is int and v>=1 for v in minimum_versions.values()),'ROLLBACK_FLOOR')
 now=dt(now_utc)
 raw={name:bytes.fromhex(data) for name,data in evidence.items()}
 need(re.fullmatch('[0-9a-f]{64}',pinned_root_hash) and sha(raw['root'])==pinned_root_hash,'BOOTSTRAP_ROOT_CHANGED')
 m={role:parse(raw[role],role,now) for role in ('root','timestamp','snapshot','targets')}
 root=m['root']['signed']
 need(type(root.get('keys')) is dict and type(root.get('roles')) is dict and all(k in root['roles'] for k in ('root','timestamp','snapshot','targets')),'ROOT_ROLES')
 for role in ('root','timestamp','snapshot','targets'):
  need(m[role]['signed']['version']>=minimum_versions[role],'ROLLBACK_VERSION')
  signatures(m[role],root,role)
 need(m['timestamp']['signed']['meta']['snapshot.json']['version']==relation(m['timestamp']['signed'],'snapshot.json',raw['snapshot'])==m['snapshot']['signed']['version'],'SNAPSHOT_VERSION')
 need(m['snapshot']['signed']['meta']['targets.json']['version']==relation(m['snapshot']['signed'],'targets.json',raw['targets'])==m['targets']['signed']['version'],'TARGETS_VERSION')
 targets=m['targets']['signed'].get('targets')
 need(type(targets) is dict and 'trusted_root.json' in targets,'TARGET_MISSING')
 info=targets['trusted_root.json'];target=raw['trusted_root_target']
 need(type(info.get('length')) is int and info['length']==len(target),'TARGET_LENGTH')
 need(info['hashes'].get('sha256')==sha(target),'TARGET_HASH')
 try:parsed=json.loads(target)
 except (ValueError,UnicodeError) as e:raise ValueError('TARGET_JSON') from e
 need(type(parsed) is dict,'TARGET_TYPE')
 return {**HOLD,'classification':'PINNED_TOP_LEVEL_TUF_CONSISTENT_HOLD',
 'top_level_tuf_signatures_valid_against_pinned_root':True,
 'target_bytes_authenticated_against_top_level_metadata':True,
 'trusted_root_target_sha256':sha(target),
 'limitations':['BOOTSTRAP_PIN_CUSTODY_NOT_INDEPENDENTLY_PROVEN',
 'NO_ROOT_ROTATION_OR_DELEGATED_TARGETS',
 'NO_LIVE_SIGSTORE_METADATA_ACQUIRED','NOT_A_TRUSTED_HISTORICAL_TIMESTAMP']}

def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(e)[:120]}
