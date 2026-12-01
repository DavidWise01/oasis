#!/usr/bin/env python3
"""AETHER-398: same-process Sigstore TUF chain and Rekor signature admission.
Produces a reproducible non-authoritative report. Independent historical custody
and trusted time are deliberately not inferred from a successful check.
"""
import argparse,hashlib,json,os,sys
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
for number in ('393','396','397'):sys.path.insert(0,str(BASE/number))
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,
 'physical_qualification_percent':0,'independent_custody_verified':False,
 'trusted_timestamp_verified':False,'historical_finality_verified':False,
 'initial_tuf_root_independently_authenticated':False}
def sha(data):return hashlib.sha256(data).hexdigest()
def canonical(data):return json.dumps(data,sort_keys=True,separators=(',',':'),
 ensure_ascii=False,allow_nan=False).encode('utf-8')
def require(ok,reason):
 if not ok:raise ValueError(reason)
def bounded_file(path,parent,limit=131072):
 path=Path(path);require(not path.is_symlink(),'SYMLINK_FILE_REJECTED')
 require(path.resolve().is_relative_to(Path(parent).resolve()),'EVIDENCE_PATH_ESCAPE')
 raw=path.read_bytes()
 require(0<len(raw)<=limit,'EVIDENCE_SIZE')
 return raw
def qualify(base=BASE,now='2026-11-30T23:00:00Z',*,tuf_checker=None,rekor_checker=None):
 """Use real artifact files; injected checkers always classify as simulated."""
 base=Path(base).resolve()
 d397=base/'397'/'evidence';d396=base/'396'/'evidence';d395=base/'395'/'evidence'
 rootpath=base/'393'/'evidence'/'sigstore-root-history-10.json'
 trust=bounded_file(d397/'trusted_root.json',d397)
 observed=bounded_file(d396/'sigstore-trusted-root-observed.json',d396)
 require(trust==observed,'TRUST_TARGET_REPOSITORY_FORK')
 checkpoint=bounded_file(d395/'rekor-v1-observed-20261130.json',d395,16384)
 root=bounded_file(rootpath,rootpath.parent)
 from importlib import import_module
 preflight=import_module('bootstrap_preflight')
 require(preflight.git_blob(root)==preflight.KNOWN_GIT_BLOB,'INITIAL_ROOT_SOURCE_FORK')
 injected=tuf_checker is not None or rekor_checker is not None
 if tuf_checker is None:tuf_checker=import_module('verify_published_tuf').check
 if rekor_checker is None:rekor_checker=import_module('verify_real_rekor').verify
 tuf=tuf_checker(now=now,file_root=rootpath,evidence=d397)
 require(type(tuf) is dict and
  tuf.get('classification')=='PUBLISHED_TUF_CHAIN_SIGNATURES_VALID_HOLD' and
  tuf.get('root_rotation_signatures_valid') is True and
  tuf.get('top_level_role_signatures_valid') is True and
  tuf.get('published_target_authenticated_to_candidate_root') is True,
  'TUF_CHAIN_NOT_VERIFIED')
 require(tuf.get('root_versions')==[10,11,12,13,14,15,16],
  'TUF_ROOT_SEQUENCE_CHANGED')
 require(tuf.get('target_sha256')==sha(trust),'TUF_TARGET_DIGEST_FORK')
 rekor=rekor_checker(observed,checkpoint)
 require(type(rekor) is dict and
  rekor.get('classification')=='REAL_REKOR_SIGNATURE_VALID_HOLD' and
  rekor.get('cryptographic_signature_valid_against_published_key') is True,
  'REKOR_SIGNATURE_NOT_VERIFIED')
 require(rekor.get('checkpoint_sha256')==sha(checkpoint),'CHECKPOINT_DIGEST_FORK')
 require(rekor.get('published_key_sha256')==sha(trust),'REKOR_KEY_TARGET_FORK')
 require(rekor.get('tree_id')=='1193050959916656506' and
  rekor.get('tree_size')==4068928388,'RECORDED_CHECKPOINT_IDENTITY_CHANGED')
 return {'schema':'AETHER-398/unified-v1',
  'classification':'SIMULATED_UNIFIED_QUALIFICATION_HOLD' if injected else
   'OFFLINE_PUBLISHED_CHAIN_AND_REKOR_SIGNATURE_HOLD',
  'checks':{'published_tuf_chain_signatures_valid':True,
   'published_target_digest_matches':True,
   'rekor_signature_matches_published_key':True,
   'real_maintained_tuf_updater_executed':False,
   'independent_bootstrap_provenance_verified':False,
   'trusted_historical_timestamp_verified':False},
  'evidence':{'bootstrap_root_sha256':sha(root),
   'trusted_root_sha256':sha(trust),
   'rekor_checkpoint_sha256':sha(checkpoint),
   'root_versions':tuf['root_versions'],
   'checkpoint_tree_id':rekor['tree_id'],
   'checkpoint_tree_size':rekor['tree_size'],
   'checkpoint_merkle_root':rekor['merkle_root']},
  'time_assumption_utc':now,
  'verification_path':'TEST_INJECTION' if injected else 'CAPTURED_REAL_ARTIFACTS',
  'limitations':['HISTORICAL_BOOTSTRAP_CUSTODY_NOT_INDEPENDENTLY_AUTHENTICATED',
   'CAPTURED_GITHUB_FILES_ARE_NOT_A_LIVE_TUF_UPDATER_REFRESH',
   'REKOR_TREE_HEAD_HAS_NO_TRUSTED_PUBLICATION_TIMESTAMP'],**HOLD}
def write_new_report(report,destination):
 require(type(report) is dict and report.get('operational_authority')=='HOLD'
  and report.get('physical_act_allowed') is False,'UNSAFE_REPORT')
 destination=Path(destination)
 require(not destination.is_symlink(),'REPORT_SYMLINK')
 destination.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(report)+b'\n'
 with destination.open('xb') as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 require(destination.read_bytes()==raw,'REPORT_READBACK_CHANGED')
 return {'classification':'WRITE_ONCE_REPORT_HOLD','report_sha256':sha(raw),
  'report_bytes':len(raw),**HOLD}
def assess(*args,**kwargs):
 try:return qualify(*args,**kwargs)
 except (ValueError,OSError,TypeError,KeyError,AttributeError,ImportError) as e:
  return {'classification':'QUARANTINE_HOLD','reason':str(e)[:160],**HOLD}
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--now-utc',default='2026-11-30T23:00:00Z')
 parser.add_argument('--out',type=Path)
 args=parser.parse_args()
 result=assess(now=args.now_utc)
 if args.out and result['classification']=='OFFLINE_PUBLISHED_CHAIN_AND_REKOR_SIGNATURE_HOLD':
  print(json.dumps(write_new_report(result,args.out),sort_keys=True))
 else:print(json.dumps(result,sort_keys=True))
 return 0 if result['classification']=='OFFLINE_PUBLISHED_CHAIN_AND_REKOR_SIGNATURE_HOLD' else 1
if __name__=='__main__':raise SystemExit(main())
