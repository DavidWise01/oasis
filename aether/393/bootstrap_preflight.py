#!/usr/bin/env python3
"""AETHER-393: Sigstore root-history exact bytes and TUF bootstrap preflight.

No self-issued GitHub-source label proves an independent, historically fixed
trust anchor. Never elevate a root-history candidate above HOLD.
"""
import argparse,hashlib,json,re
from pathlib import Path

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "tuf_bootstrap_independently_authenticated":False,
      "tuf_root_signature_verified":False}
KNOWN_SOURCE="sigstore/root-signing"
KNOWN_PATH="metadata/root_history/10.root.json"
KNOWN_GIT_BLOB="3f18ee74ca6415a3a8dbdc30be69fc1b1703c02f"
MAX_ROOT=131072

def need(ok,why):
 if not ok:raise ValueError(why)
def sha256(raw):return hashlib.sha256(raw).hexdigest()
def git_blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def exact(d,fields,why):need(type(d) is dict and set(d)==set(fields),why)
def inspect_root(raw,expected_blob):
 need(type(raw) is bytes and 1<=len(raw)<=MAX_ROOT,"ROOT_BYTE_BOUND")
 need(type(expected_blob) is str and re.fullmatch("[0-9a-f]{40}",expected_blob),"BLOB_ID_FORMAT")
 need(git_blob(raw)==expected_blob,"ROOT_SOURCE_BLOB_CHANGED")
 try:doc=json.loads(raw)
 except (ValueError,UnicodeError) as e:raise ValueError("ROOT_JSON_INVALID") from e
 exact(doc,{"signed","signatures"},"ROOT_ENVELOPE_SCHEMA")
 root=doc["signed"]
 need(type(root) is dict and root.get("_type")=="root","ROOT_ROLE")
 need(type(root.get("version")) is int and root["version"]>=1,"ROOT_VERSION")
 need(type(root.get("keys")) is dict and len(root["keys"])>0,"ROOT_KEYS")
 need(type(root.get("roles")) is dict and "root" in root["roles"],"ROOT_ROLES")
 role=root["roles"]["root"]
 need(type(role) is dict and type(role.get("keyids")) is list and
      type(role.get("threshold")) is int and
      1<=role["threshold"]<=len(set(role["keyids"])),"ROOT_THRESHOLD")
 need(all(type(k) is str and k in root["keys"] for k in role["keyids"]),"UNKNOWN_ROOT_KEY")
 signatures=doc["signatures"]
 need(type(signatures) is list and len(signatures)<=64,"ROOT_SIGNATURE_LIST")
 need(all(type(s) is dict and set(s)=={"keyid","sig"} for s in signatures),"ROOT_SIGNATURE_SCHEMA")
 return {"git_blob_sha1":git_blob(raw),"raw_sha256":sha256(raw),
         "length":len(raw),"root_version":root["version"],
         "declared_root_threshold":role["threshold"],
         "declared_signature_entries":len(signatures)}
def qualify(candidate_bytes,source):
 exact(source,{"repository","path","git_blob_sha1","capture_mode"},"SOURCE_SCHEMA")
 need(source["repository"]==KNOWN_SOURCE and source["path"]==KNOWN_PATH,"SOURCE_IDENTITY_CHANGED")
 need(source["capture_mode"]=="GITHUB_CONTENTS_API_OBSERVATION","SOURCE_MODE")
 # Immutable phase-level known blob, not a separate independently held SHA256 pin.
 need(source["git_blob_sha1"]==KNOWN_GIT_BLOB,"KNOWN_BLOB_PIN_CHANGED")
 info=inspect_root(candidate_bytes,KNOWN_GIT_BLOB)
 need(info["root_version"]==10,"EXPECTED_ROOT_VERSION")
 return {**HOLD,"classification":"OBSERVED_SIGSTORE_BOOTSTRAP_CANDIDATE_HOLD",
         "source_repository":KNOWN_SOURCE,"source_path":KNOWN_PATH,
         **info,"limits":["GITHUB_BLOB_SHA1_ONLY_IDENTIFIES_CANDIDATE_BYTES",
                        "NO_INDEPENDENT_CUSTODY_OF_BOOTSTRAP_PIN",
                        "NO_TUF_METADATA_SIGNATURES_CRYPTOGRAPHICALLY_CHECKED",
                        "NO_LIVE_TUF_UPDATER_OR_REKOR_CHECKPOINT"]}
def assess(*args):
 try:return qualify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:140]}
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--candidate",type=Path,default=Path(__file__).resolve().parent/"evidence"/"sigstore-root-history-10.json")
 args=ap.parse_args()
 source={"repository":KNOWN_SOURCE,"path":KNOWN_PATH,
         "git_blob_sha1":KNOWN_GIT_BLOB,"capture_mode":"GITHUB_CONTENTS_API_OBSERVATION"}
 result=assess(args.candidate.read_bytes(),source)
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"]=="OBSERVED_SIGSTORE_BOOTSTRAP_CANDIDATE_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
