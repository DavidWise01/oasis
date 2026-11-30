#!/usr/bin/env python3
"""AETHER-368: compose frozen signed checkpoints, Merkle inclusion and consistency. HOLD."""
import hashlib,json,re,sys
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(BASE/'366'),str(BASE/'367'),str(BASE/'365')]
from inclusion import verify as verify_inclusion_bundle
from consistency import verify_consistency
from checkpoint_qualification import check_signed
from cryptography.hazmat.primitives.serialization import load_pem_public_key
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,
'physical_qualification_percent':0,'independent_custody_verified':False,
'historical_finality_verified':False,'trusted_timestamp_verified':False}
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(v):return hashlib.sha256(canon(v)).hexdigest()
def need(b,msg):
 if not b:raise ValueError(msg)
def h64(s):return isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s) is not None
def qualify(bundle,frozen_plan_sha):
 need(isinstance(bundle,dict) and set(bundle)=={'schema','plan','plan_pin','old_checkpoint','new_checkpoint','historical_pin','history_digest','leaf_index','inclusion_proof','consistency_proof','observers'},'BUNDLE_SCHEMA')
 need(bundle['schema']=='AETHER-368/composition-v1','BUNDLE_VERSION')
 plan=bundle['plan']
 need(isinstance(plan,dict) and set(plan)=={'schema','log_id','log_public_pem','log_key_sha256','old_checkpoint_sha256','new_checkpoint_sha256','observer_ids'},'PLAN_SCHEMA')
 need(plan['schema']=='AETHER-368/plan-v1' and sha(plan)==frozen_plan_sha and bundle['plan_pin']==frozen_plan_sha,'FROZEN_PLAN_PIN_CHANGED')
 old,new=bundle['old_checkpoint'],bundle['new_checkpoint']
 need(isinstance(old,dict) and isinstance(new,dict),'CHECKPOINT_FORMAT')
 need(old.get('log_id')==new.get('log_id')==plan['log_id'],'LOG_ID_MISMATCH')
 need(h64(bundle['historical_pin']) and bundle['historical_pin']==plan['old_checkpoint_sha256'] and sha(old)==bundle['historical_pin'],'HISTORICAL_CHECKPOINT_PIN_CHANGED')
 need(sha(new)==plan['new_checkpoint_sha256'],'NEW_CHECKPOINT_PIN_CHANGED')
 need(type(old.get('size')) is int and type(new.get('size')) is int and 1<=old['size']<=new['size']<=64,'CHECKPOINT_ROLLBACK')
 inclusion_plan={'schema':'AETHER-366/pinned-inclusion-v1','log_id':plan['log_id'],'log_public_pem':plan['log_public_pem'],'log_key_sha256':plan['log_key_sha256'],'checkpoint_sha256':plan['new_checkpoint_sha256'],'observer_ids':plan['observer_ids']}
 obs=bundle['observers']
 need(isinstance(obs,list) and len(obs)==3,'OBSERVER_COUNT')
 ids=set()
 for item in obs:
  need(isinstance(item,dict) and set(item)=={'observer_id','old_checkpoint_sha256','new_checkpoint_sha256','history_sha256','leaf_index'},'OBSERVER_SCHEMA')
  w=item['observer_id'];need(w not in ids,'OBSERVER_REUSED');ids.add(w)
  need(item['old_checkpoint_sha256']==bundle['historical_pin'],'OBSERVER_OLD_FORK')
 inc_obs=[{'observer_id':o['observer_id'],'checkpoint_sha256':o['new_checkpoint_sha256'],'history_sha256':o['history_sha256'],'leaf_index':o['leaf_index']} for o in obs]
 inc=verify_inclusion_bundle(inclusion_plan,sha(inclusion_plan),new,sha(new),bundle['history_digest'],bundle['leaf_index'],bundle['inclusion_proof'],inc_obs)
 check_signed(old,load_pem_public_key(plan['log_public_pem'].encode()))
 verify_consistency(old['size'],new['size'],old['root'],new['root'],bundle['consistency_proof'])
 need(inc['synthetic_inclusion_valid'] is True,'INCLUSION_GATE')
 return {**HOLD,'signed_checkpoints_valid':True,'inclusion_valid':True,'consistency_valid':True,'synthetic_observers_agree':True,'classification':'COMPOSITE_CRYPTOGRAPHIC_HOLD','reasons':['CALLER_SUPPLIED_HISTORICAL_PIN','UNAUTHENTICATED_OBSERVERS','NO_INDEPENDENT_PUBLICATION_OR_TRUSTED_TIME']}
def assess(*args):
 try:return qualify(*args)
 except (ValueError,TypeError,KeyError,ImportError) as ex:return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(ex)[:120]}
