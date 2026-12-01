#!/usr/bin/env python3
"""AETHER-403: bounded, fail-closed execution of frozen qualification commands.

This produces fresh first-party CI diagnostic evidence. It does not establish
that AETHER-398 ran, authenticate historical custody, or confer authority.
"""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
PHASES=("397","396","398")
CHECKS=(
 ("tuf_published_chain",(sys.executable,str(BASE/"397/verify_published_tuf.py"))),
 ("rekor_signed_checkpoint",(sys.executable,str(BASE/"396/verify_real_rekor.py"))),
 ("tuf_adversarial_suite",(sys.executable,"-m","unittest","discover","-s",str(BASE/"397"),"-p","test_*.py","-v")),
 ("rekor_adversarial_suite",(sys.executable,"-m","unittest","discover","-s",str(BASE/"396"),"-p","test_*.py","-v")),
 ("unified_adversarial_suite",(sys.executable,"-m","unittest","discover","-s",str(BASE/"398"),"-p","test_*.py","-v")),
 ("unified_real_evidence",(sys.executable,str(BASE/"398/unified_qualification.py"))),
)
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False,
 "independent_bootstrap_custody_verified":False}
MAX_OUT=16384

def insist(ok,msg):
 if not ok:raise ValueError(msg)
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def redact(raw):
 """Keep a bounded printable excerpt, not untrusted full stdout/logs."""
 lines=raw.decode("utf-8","replace").splitlines()
 safe=[]
 for line in lines[:120]:
  if any(word in line.lower() for word in ("authorization","password","token","secret","private key")):
   safe.append("[sensitive line withheld]")
  else:safe.append(line[:200])
 return "\n".join(safe)[-4096:]
def command_runner(command,timeout=90):
 insist(type(command) in (tuple,list) and all(type(c) is str for c in command),"COMMAND_SHAPE")
 insist(tuple(command) in [v for _,v in CHECKS],"UNAPPROVED_COMMAND")
 try:
  done=subprocess.run(command,cwd=BASE,capture_output=True,timeout=timeout,check=False)
  output=(done.stdout+b"\n"+done.stderr)[:MAX_OUT]
  return {"exit_code":done.returncode,"timed_out":False,
          "output_sha256_truncated":sha(output),"excerpt":redact(output)}
 except subprocess.TimeoutExpired as e:
  partial=((e.stdout or b"")+(e.stderr or b""))[:MAX_OUT]
  return {"exit_code":None,"timed_out":True,
          "output_sha256_truncated":sha(partial),"excerpt":redact(partial)}
def inspect(runner=command_runner,identity=None):
 identity=identity or {}
 insist(type(identity) is dict,"IDENTITY_SCHEMA")
 results=[]
 for name,command in CHECKS:
  try:r=runner(command)
  except (OSError,ValueError,TypeError) as e:
   r={"exit_code":None,"timed_out":False,"excerpt":"[runner exception: "+type(e).__name__+"]",
      "output_sha256_truncated":None}
  insist(type(r) is dict and set(r)=={"exit_code","timed_out","excerpt","output_sha256_truncated"},
         "RUNNER_RESULT_SCHEMA")
  insist(r["exit_code"] is None or type(r["exit_code"]) is int,"EXIT_CODE_SCHEMA")
  insist(type(r["timed_out"]) is bool and type(r["excerpt"]) is str
      and len(r["excerpt"])<=4096,"RUNNER_BOUND")
  results.append({"check":name,"outcome":"PASS" if r["exit_code"]==0 and not r["timed_out"] else "FAIL_OR_UNKNOWN",
                  **r})
 first=next((v["check"] for v in results if v["outcome"]!="PASS"),None)
 return {**HOLD,"schema":"AETHER-403/diagnostic-v1",
  "classification":"FROZEN_CHECKS_EXECUTED_HOLD" if first is None else "FROZEN_CHECK_FAILURE_OR_UNKNOWN_HOLD",
  "first_nonpassing_check":first,"checks":results,
  "runner_claim":{"workflow":"aether403-self-diagnostic.yml",
    "run_id":str(identity.get("run_id",""))[:64],
    "commit":str(identity.get("sha",""))[:64]},
  "limits":["EXECUTION_IS_AETHER403_NOT_PROOF_AETHER398_RAN",
   "GITHUB_IS_NOT_AN_INDEPENDENT_HISTORICAL_WITNESS"]}
def save(result,path):
 insist(result.get("operational_authority")=="HOLD" and result.get("physical_act_allowed") is False,
        "AUTHORITY_FORGERY")
 path=Path(path)
 insist(not path.is_symlink(),"OUTPUT_SYMLINK")
 path.parent.mkdir(parents=True,exist_ok=True)
 raw=canon(result)+b"\n"
 with path.open("xb") as f:
  f.write(raw)
  f.flush();os.fsync(f.fileno())
 insist(path.read_bytes()==raw,"OUTPUT_READBACK")
 return sha(raw)
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 result=inspect(identity={"run_id":os.getenv("GITHUB_RUN_ID",""),
   "sha":os.getenv("GITHUB_SHA","")})
 h=save(result,args.output)
 print(json.dumps({"classification":result["classification"],
   "first_nonpassing_check":result["first_nonpassing_check"],"report_sha256":h,
   "operational_authority":"HOLD"},sort_keys=True))
 return 0 if result["classification"]=="FROZEN_CHECKS_EXECUTED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
