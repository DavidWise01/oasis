"""AETHER-467: exact-byte cross-process recovery receipt reconciliation.

Original AETHER-465 and AETHER-466 source bytes remain untouched.
A GitHub-hosted reread of GitHub evidence is not independent external custody.
"""
import argparse,hashlib,io,json,os,zipfile
from pathlib import Path

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"historical_finality_verified":False,
      "trusted_timestamp_verified":False,"distinct_custody_domains":1}
GENESIS="fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c"
EXPECTED={
 "aether465":{"artifact_id":15633242795,"zip_sha256":"6a4fd9fe4760d06badad02bac9c83f98214129b1dd856b6d64877d6c6cb968bd",
   "member":"transaction.json","classification":"LOCAL_TRANSACTION_HISTORY_VALID_HOLD"},
 "aether466":{"artifact_id":15635375108,"zip_sha256":"94915eeb5bc7b9464f8e0dc2f11072504db56e44abfe0d8f67fcafe9631ccb0f",
   "member":"recovery.json","classification":"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD"}}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def receipt(code,**kw):return {**HOLD,"classification":code,**kw}
def inspect_zip(name,raw):
    pin=EXPECTED[name]
    if type(raw) is not bytes or not 0<len(raw)<=1048576:
        return "ARCHIVE_BYTES_UNOBSERVED_HOLD",None,None
    if sha(raw)!=pin["zip_sha256"]:
        return "ARCHIVE_DIGEST_FORK_HOLD",None,None
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries=z.infolist()
            if len(entries)!=1 or entries[0].filename!=pin["member"] or entries[0].is_dir() or not 0<entries[0].file_size<=65536:
                return "ARCHIVE_MEMBER_IDENTITY_FORK_HOLD",None,None
            data=z.read(entries[0])
        value=json.loads(data)
    except (zipfile.BadZipFile,ValueError,TypeError,RuntimeError,UnicodeDecodeError):
        return "ARCHIVE_MEMBER_UNREADABLE_HOLD",None,None
    if type(value) is not dict or value.get("classification")!=pin["classification"]:
        return "ARCHIVE_MEMBER_CLASSIFICATION_FORK_HOLD",None,None
    if any(type(value.get(k)) is not type(v) or value.get(k)!=v for k,v in HOLD.items()):
        return "ARCHIVE_MEMBER_GOVERNANCE_FORK_HOLD",None,None
    return "ORIGINAL_ARCHIVE_QUALIFIED_GITHUB_HOLD",value,sha(data)
def reconcile(z465,z466,external=None):
    s465,r465,h465=inspect_zip("aether465",z465)
    s466,r466,h466=inspect_zip("aether466",z466)
    if s465!="ORIGINAL_ARCHIVE_QUALIFIED_GITHUB_HOLD" or s466!="ORIGINAL_ARCHIVE_QUALIFIED_GITHUB_HOLD":
        return receipt("ORIGINAL_RECOVERY_ARCHIVE_RECONCILIATION_BLOCKED_HOLD",
                       aether465_status=s465,aether466_status=s466)
    if (r465.get("head_sha256")!=GENESIS or r466.get("head_sha256")!=GENESIS
        or type(r465.get("quarantined_count")) is not int or r465["quarantined_count"]!=0
        or type(r466.get("quarantined_count")) is not int or r466["quarantined_count"]!=0
        or type(r465.get("accepted_witness_count")) is not int or r465["accepted_witness_count"]!=0
        or type(r466.get("accepted_witness_count")) is not int or r466["accepted_witness_count"]!=0
        or type(r466.get("conflict_count")) is not int or r466["conflict_count"]!=0
        or r466.get("independent_storage_custody_verified") is not False):
        return receipt("RECOVERY_ANCESTRY_OR_STORAGE_AUTHORITY_FORK_HOLD")
    if external is not None:
        return receipt("UNANCHORED_EXTERNAL_STORAGE_CLAIM_QUARANTINED_HOLD",
                       original_465_member_sha256=h465,original_466_member_sha256=h466,
                       external_storage_proof_verified=False)
    return receipt("TWO_ORIGINAL_RECOVERY_RECEIPTS_RECONCILED_GITHUB_HOLD",
                   aether465_artifact_id=EXPECTED["aether465"]["artifact_id"],
                   aether466_artifact_id=EXPECTED["aether466"]["artifact_id"],
                   original_465_zip_sha256=EXPECTED["aether465"]["zip_sha256"],
                   original_466_zip_sha256=EXPECTED["aether466"]["zip_sha256"],
                   original_465_member_sha256=h465,original_466_member_sha256=h466,
                   original_head_sha256=GENESIS,accepted_witness_count=0,
                   independent_external_storage_observed=False,
                   historical_originals_amended=False)
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--zip465",required=True,type=Path)
    a.add_argument("--zip466",required=True,type=Path)
    a.add_argument("--out",required=True,type=Path)
    args=a.parse_args()
    try: result=reconcile(args.zip465.read_bytes(),args.zip466.read_bytes())
    except OSError:result=receipt("ORIGINAL_RECEIPTS_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    raw=canonical(result)+b"\n"
    with args.out.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=raw:raise SystemExit("OUTPUT_READBACK")
    print(result["classification"])
    return 0 if result["classification"]=="TWO_ORIGINAL_RECOVERY_RECEIPTS_RECONCILED_GITHUB_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
