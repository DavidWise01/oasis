"""AETHER-392: same-process TUF acquisition + Rekor checkpoint verification.
Default no network; injected paths are always SIMULATED and never custody proof.
"""
import argparse,hashlib,json,sys
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
for phase in ('387','390','391'):sys.path.insert(0,str(HERE/phase))
import rekor_v1,tuf_acquisition,trusted_rekor
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,
 'physical_qualification_percent':0,'independent_custody_verified':False,
 'trusted_timestamp_verified':False,'historical_finality_verified':False,
 'historical_root_custody_verified':False}
def sha(data):return hashlib.sha256(data).hexdigest()
def require(ok,reason):
 if not ok:raise ValueError(reason)
def run(root_bytes,pinned_root_sha256,work_dir,*,online=False,
        _testing_updater_factory=None,_testing_rekor_fetch=None,_testing_clock=None):
 """Never admit a caller-supplied serialized success receipt."""
 if not online:return {**HOLD,'classification':'NOT_ATTEMPTED_HOLD'}
 testing=any(x is not None for x in (_testing_updater_factory,_testing_rekor_fetch,_testing_clock))
 if testing:require(_testing_updater_factory is not None and _testing_rekor_fetch is not None,'INCOMPLETE_TEST_INJECTION')
 receipt=tuf_acquisition.acquire(root_bytes,pinned_root_sha256,work_dir,
                                 updater_factory=_testing_updater_factory)
 require(receipt['classification'] in ('TUF_CLIENT_VERIFIED_HOLD',
         'INJECTED_TUF_CLIENT_HOLD'),'TUF_ACQUISITION_NOT_VERIFIED')
 target_path=Path(work_dir).resolve()/'targets'/'trusted_root.json'
 require(target_path.is_file() and not target_path.is_symlink(),'TARGET_FILE_MISSING')
 target=target_path.read_bytes()
 require(sha(target)==receipt['target_sha256'] and len(target)==receipt['target_bytes'],
         'TARGET_POST_ACQUISITION_FORK')
 response_bytes=(_testing_rekor_fetch if testing else rekor_v1.live_fetch)()
 now=(_testing_clock or (lambda:datetime.now(timezone.utc)))()
 require(type(now) is datetime and now.tzinfo is not None,'CLOCK_INVALID')
 observed=now.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
 if testing:
  # An injected updater cannot produce a trusted result; mock cryptography is
  # isolated here and remains explicitly simulated in the final output.
  test_receipt={**receipt,'classification':'TUF_CLIENT_VERIFIED_HOLD',
                'tuf_client_executed':True}
  verified=trusted_rekor.verify(target,test_receipt,response_bytes,observed)
 else:
  require(receipt['classification']=='TUF_CLIENT_VERIFIED_HOLD' and
          receipt['tuf_client_executed'] is True,'REAL_TUF_REQUIRED')
  verified=trusted_rekor.verify(target,receipt,response_bytes,observed)
 require(verified['signature_valid_against_target_key'] is True,'SIGNED_CHECKPOINT_REQUIRED')
 return {**HOLD,
  'classification':'SIMULATED_SAME_PROCESS_CHAIN_HOLD' if testing else 'SAME_PROCESS_TUF_REKOR_CHAIN_HOLD',
  'live_client_executed':not testing,'tuf_target_sha256':sha(target),
  'rekor_response_sha256':sha(response_bytes),'bootstrap_root_sha256':receipt['bootstrap_root_sha256'],
  'claimed_observation_utc':observed,'checkpoint_tree_size':verified['checkpoint_tree_size'],
  'signature_valid_against_selected_key':True,
  'limits':['BOOTSTRAP_ROOT_INDEPENDENCE_NOT_PROVEN',
            'SIGNED_CHECKPOINT_DOES_NOT_PROVE_HISTORICAL_TIME',
            'NO_INDEPENDENT_CUSTODY_WITNESS']}
def assess(*args,**kwargs):
 try:return run(*args,**kwargs)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,RuntimeError) as ex:
  return {**HOLD,'classification':'QUARANTINE_HOLD','reason':str(ex)[:160]}
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--online',action='store_true')
 parser.add_argument('--root-file',type=Path,required=True)
 parser.add_argument('--root-sha256',required=True)
 parser.add_argument('--work-dir',type=Path,required=True)
 args=parser.parse_args()
 if not args.online:
  print(json.dumps({**HOLD,'classification':'NOT_ATTEMPTED_HOLD'}));return 0
 result=assess(args.root_file.read_bytes(),args.root_sha256,args.work_dir,online=True)
 print(json.dumps(result,sort_keys=True))
 return 0 if result['classification']=='SAME_PROCESS_TUF_REKOR_CHAIN_HOLD' else 1
if __name__=='__main__':raise SystemExit(main())
