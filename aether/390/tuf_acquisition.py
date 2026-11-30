#!/usr/bin/env python3
"""AETHER-390-RS: explicitly opted-in python-tuf acquisition; independent custody HOLD."""
import argparse,hashlib,json,re
from pathlib import Path

MIRROR="https://tuf-repo-cdn.sigstore.dev/"
TARGET="trusted_root.json"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "rekor_checkpoint_signature_verified":False}
def sha(data):return hashlib.sha256(data).hexdigest()
def need(ok,why):
 if not ok:raise ValueError(why)
def verify_bootstrap(raw,pin):
 need(type(raw) is bytes and 1<=len(raw)<=131072,"ROOT_BOUND")
 need(isinstance(pin,str) and re.fullmatch("[a-f0-9]{64}",pin) and sha(raw)==pin,"BOOTSTRAP_PIN_CHANGED")
 try:obj=json.loads(raw)
 except (ValueError,UnicodeError) as exc:raise ValueError("ROOT_JSON_INVALID") from exc
 need(type(obj) is dict and type(obj.get("signed")) is dict
      and obj["signed"].get("_type")=="root" and type(obj.get("signatures")) is list,"ROOT_SCHEMA")
 return sha(raw)
def acquire(bootstrap_root,expected_root_sha256,work_dir,updater_factory=None):
 """Real mode uses tuf.ngclient.Updater; injected factory is marked as a mock."""
 root_digest=verify_bootstrap(bootstrap_root,expected_root_sha256)
 base=Path(work_dir).resolve()
 meta=(base/"metadata").resolve();targets=(base/"targets").resolve()
 need(base!=Path("/") and not base.is_symlink(),"WORKDIR_INVALID")
 meta.mkdir(parents=True,exist_ok=True)
 targets.mkdir(parents=True,exist_ok=True)
 if updater_factory is None:
  try:from tuf.ngclient import Updater
  except ImportError as exc:raise RuntimeError("PYTHON_TUF_NOT_INSTALLED") from exc
  updater_factory=Updater
  injected=False
 else:injected=True
 updater=updater_factory(metadata_dir=str(meta),metadata_base_url=MIRROR,
                         target_dir=str(targets),target_base_url=MIRROR+"targets/",
                         bootstrap=bootstrap_root)
 updater.refresh()
 info=updater.get_targetinfo(TARGET)
 need(info is not None,"TARGET_NOT_FOUND")
 path=Path(updater.download_target(info)).resolve()
 need(path.is_relative_to(targets),"TARGET_PATH_ESCAPE")
 raw=path.read_bytes()
 need(1<=len(raw)<=131072,"TARGET_BOUND")
 hashes=info.hashes
 need(type(hashes) is dict and hashes.get("sha256")==sha(raw),"TARGET_HASH_MISMATCH")
 need(type(info.length) is int and info.length==len(raw),"TARGET_LENGTH_MISMATCH")
 try:obj=json.loads(raw)
 except (ValueError,UnicodeError) as exc:raise ValueError("TARGET_JSON_INVALID") from exc
 need(type(obj) is dict,"TARGET_SCHEMA")
 return {**HOLD,"classification":"INJECTED_TUF_CLIENT_HOLD" if injected else "TUF_CLIENT_VERIFIED_HOLD",
         "bootstrap_root_sha256":root_digest,"target_sha256":sha(raw),
         "target_bytes":len(raw),"target_name":TARGET,
         "tuf_client_executed":not injected,
         "reasons":["BOOTSTRAP_ROOT_OUTSIDE_CUSTODY_UNVERIFIED",
                    "NO_LIVE_REKOR_SIGNATURE_VERIFIED",
                    "NO_AUTHENTICATED_HISTORICAL_TIMESTAMP"]}
def assess(*args,**kwargs):
 try:return acquire(*args,**kwargs)
 except (ValueError,TypeError,KeyError,OSError,RuntimeError) as exc:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(exc)[:120]}
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--online",action="store_true")
 ap.add_argument("--bootstrap-root",type=Path,required=True)
 ap.add_argument("--root-sha256",required=True)
 ap.add_argument("--work-dir",type=Path,required=True)
 args=ap.parse_args()
 if not args.online:
  print(json.dumps({**HOLD,"classification":"NOT_ATTEMPTED_HOLD","reason":"EXPLICIT_ONLINE_OPT_IN_REQUIRED"}))
  return 0
 result=assess(args.bootstrap_root.read_bytes(),args.root_sha256,args.work_dir)
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"]=="TUF_CLIENT_VERIFIED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
