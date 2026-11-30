#!/usr/bin/env python3
"""AETHER-366-RS: bounded RFC6962-style inclusion proof against a pinned checkpoint.
All pins and proofs are caller supplied: evidence of live independent custody is absent.
"""
import base64, hashlib, json, re
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
def canon(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(x): return hashlib.sha256(canon(x)).hexdigest()
def h64(x): return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def require(ok,why):
    if not ok: raise ValueError(why)
def exact(x,keys,why): require(isinstance(x,dict) and set(x)==set(keys),why)
def leaf_hash(leaf):
    require(h64(leaf),'BAD_LEAF')
    return hashlib.sha256(b'\x00'+bytes.fromhex(leaf)).digest()
def inner(left,right): return hashlib.sha256(b'\x01'+left+right).digest()
def split(n): return 1<<((n-1).bit_length()-1)
def root(leaves):
    require(isinstance(leaves,list) and 1<=len(leaves)<=64,'LEAF_BOUND')
    if len(leaves)==1:return leaf_hash(leaves[0])
    k=split(len(leaves));return inner(root(leaves[:k]),root(leaves[k:]))
def proof(leaves,index):
    require(type(index) is int and 0<=index<len(leaves),'INDEX_RANGE')
    root(leaves)
    if len(leaves)==1:return []
    k=split(len(leaves))
    if index<k:return proof(leaves[:k],index)+[root(leaves[k:]).hex()]
    return proof(leaves[k:],index-k)+[root(leaves[:k]).hex()]
def verify_inclusion(digest,index,size,siblings,expected_root):
    require(h64(digest) and h64(expected_root),'HASH_FORMAT')
    require(type(index) is int and type(size) is int and 1<=size<=64 and 0<=index<size,'INDEX_OR_SIZE')
    require(isinstance(siblings,list) and len(siblings)<=6 and all(h64(x) for x in siblings),'PROOF_FORMAT')
    acc=leaf_hash(digest);pos=0
    def walk(i,n):
        nonlocal acc,pos
        if n==1:return
        k=split(n)
        if i<k:
            walk(i,k)
            require(pos<len(siblings),'PROOF_TOO_SHORT')
            acc=inner(acc,bytes.fromhex(siblings[pos]))
        else:
            walk(i-k,n-k)
            require(pos<len(siblings),'PROOF_TOO_SHORT')
            acc=inner(bytes.fromhex(siblings[pos]),acc)
        pos+=1
    walk(index,size)
    require(pos==len(siblings),'PROOF_TOO_LONG')
    require(acc.hex()==expected_root,'INCLUSION_MISMATCH')
    return True

def verify(plan,plan_pin,checkpoint,external_checkpoint_pin,history_digest,index,siblings,observer_exports):
    exact(plan,{'schema','log_id','log_public_pem','log_key_sha256','checkpoint_sha256','observer_ids'},'PLAN_SCHEMA')
    require(plan['schema']=='AETHER-366/pinned-inclusion-v1' and sha(plan)==plan_pin,'PLAN_PIN_CHANGED')
    pem=plan['log_public_pem']
    require(isinstance(pem,str) and hashlib.sha256(pem.encode()).hexdigest()==plan['log_key_sha256'],'KEY_PIN_CHANGED')
    try:key=load_pem_public_key(pem.encode())
    except (ValueError,TypeError) as exc:raise ValueError('KEY_PARSE') from exc
    require(isinstance(key,Ed25519PublicKey),'KEY_TYPE')
    exact(checkpoint,{'schema','log_id','size','root','issued_utc_claim','signature_b64'},'CHECKPOINT_SCHEMA')
    require(checkpoint['schema']=='AETHER-365/checkpoint-v1' and checkpoint['log_id']==plan['log_id'],'LOG_ID_CHANGED')
    require(type(checkpoint['size']) is int and 1<=checkpoint['size']<=64 and h64(checkpoint['root']),'CHECKPOINT_SIZE_ROOT')
    require(isinstance(checkpoint['issued_utc_claim'],str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',checkpoint['issued_utc_claim']) is not None,'TIME_FORMAT')
    try:
        sig=base64.b64decode(checkpoint['signature_b64'],validate=True)
        require(len(sig)==64,'SIGNATURE_LENGTH')
        key.verify(sig,canon({k:v for k,v in checkpoint.items() if k!='signature_b64'}))
    except (ValueError,TypeError,InvalidSignature) as exc:raise ValueError('CHECKPOINT_SIGNATURE_INVALID') from exc
    require(h64(external_checkpoint_pin) and external_checkpoint_pin==plan['checkpoint_sha256'] and sha(checkpoint)==external_checkpoint_pin,'EXTERNAL_CHECKPOINT_PIN_CHANGED')
    verify_inclusion(history_digest,index,checkpoint['size'],siblings,checkpoint['root'])
    ids=plan['observer_ids']
    require(isinstance(ids,list) and len(ids)==3 and len(set(ids))==3 and all(isinstance(x,str) and re.fullmatch('[a-z][a-z0-9-]{2,31}',x) for x in ids),'OBSERVER_ROSTER')
    require(isinstance(observer_exports,list) and len(observer_exports)==3,'OBSERVER_COUNT')
    seen=set()
    for item in observer_exports:
        exact(item,{'observer_id','checkpoint_sha256','history_sha256','leaf_index'},'OBSERVER_SCHEMA')
        w=item['observer_id'];require(w in ids and w not in seen,'OBSERVER_REUSE');seen.add(w)
        require(item['checkpoint_sha256']==external_checkpoint_pin and item['history_sha256']==history_digest and type(item['leaf_index']) is int and item['leaf_index']==index,'OBSERVER_CONFLICT')
    return {**HOLD,'synthetic_inclusion_valid':True,'synthetic_three_observer_agreement':True,'classification':'OFFLINE_PINNED_INCLUSION_HOLD',
            'reasons':['EXTERNAL_PIN_CALLER_SUPPLIED','OBSERVER_EXPORTS_UNAUTHENTICATED','NO_TRUSTED_TIME_OR_INDEPENDENT_RETRIEVAL']}
def assess(*args):
    try:return verify(*args)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(exc)[:120]}
