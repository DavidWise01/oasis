"""AETHER-449: acquire original 445 ZIP, validate archive, reread 444, preserve HOLD."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"448"))
sys.path.insert(0,str(ROOT/"446"))
sys.path.insert(0,str(ROOT/"445"))
import diagnose as d
import reconcile as q
import diagnostic_receipt as old

HOLD={**q.HOLD,"distinct_custody_domains":1,"independent_original_444_custody":False}
SUCCESS=q.verify.__name__
def result(stage,classification,**fields):
    return {**HOLD,"stage":stage,"classification":classification,**fields}

def acquire(probe=d.probe, api=old.api, fetch=old.fetch, fresh=old.live):
    discovery=probe()
    if discovery["classification"]!="ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD":
        return result("discovery","AETHER448_DISCOVERY_NOT_QUALIFIED_HOLD",
                      prior_classification=discovery["classification"])
    run_id=discovery["run_445_id"]
    art_id=discovery["artifact_445_id"]
    evidence={"source_445_run_id":run_id,"source_445_artifact_id":art_id}
    try:
        run=api("/runs/"+str(run_id))
        attempt=run.get("run_attempt")
        if type(attempt) is not int or attempt!=discovery["run_445_attempt"]:
            raise q.ValueError("SOURCE_445_ATTEMPT_FORK")
        jobs=api("/runs/"+str(run_id)+"/attempts/"+str(attempt)+"/jobs?per_page=100")
        arts=api("/runs/"+str(run_id)+"/artifacts?per_page=100")
        if not d.page_complete(jobs,"jobs") or not d.page_complete(arts,"artifacts"):
            return result("metadata","ARCHIVE_PAGINATION_UNRESOLVED_HOLD",**evidence)
        j=d.singleton(jobs["jobs"],lambda x:x.get("id")==discovery["job_445_id"]
                      and x.get("name")==q.JOB_445,
                      "JOB_NOT_FOUND_HOLD","JOB_AMBIGUOUS_HOLD")
        a=d.singleton(arts["artifacts"],lambda x:x.get("id")==art_id
                      and x.get("name")==q.ARTIFACT_445,
                      "ARTIFACT_NOT_FOUND_HOLD","ARTIFACT_AMBIGUOUS_HOLD")
        if a.get("expired") is not False:
            return result("archive","ARCHIVE_EXPIRED_OR_UNVERIFIED_HOLD",**evidence)
        raw=fetch("/artifacts/"+str(art_id)+"/zip")
        body, archived=q.unpack(raw)
        evidence.update({"original_445_zip_sha256":q.digest(raw),
                         "original_445_member_sha256":q.digest(body)})
        # Establish run/job/artifact identity before trusting the embedded 444 reference.
        if not (run.get("head_sha")==q.PIN_445 and
                run.get("path") in (q.WORKFLOW_445,q.WORKFLOW_445+"@refs/heads/main")
                and run.get("status")=="completed" and
                j.get("run_id")==run_id and j.get("run_attempt")==attempt
                and j.get("status")=="completed" and j.get("conclusion") in ("success","failure")
                and type(a.get("workflow_run")) is dict
                and a["workflow_run"].get("id")==run_id):
            return result("archive","SOURCE_445_IDENTITY_FORK_HOLD",**evidence)
        if archived.get("classification") not in q.ALLOWED_445:
            return result("archive","SOURCE_445_CLASSIFICATION_FORK_HOLD",**evidence)
        source444=archived.get("source_444_run_id")
        if type(source444) is not int or source444<=0:
            return result("original","ORIGINAL_444_RUN_ID_UNQUALIFIED_HOLD",**evidence)
        evidence["source_444_run_id"]=source444
        fresh_record=fresh(source444)
        checked=q.verify(run,j,a,raw,fresh_record)
        return {**checked,"stage":"exact_same_provider_reread"}
    except d.DiagnosticError as exc:
        return result("metadata",exc.code,**evidence)
    except (ValueError,KeyError,TypeError,AttributeError) as exc:
        return result("qualification","SOURCE_BYTES_OR_IDENTITIES_QUARANTINED_HOLD",
                      reason=str(exc)[:100],**evidence)
    except Exception as exc:
        # Fail closed without logging credentials, exception messages, or raw artifacts.
        return result("acquisition","LIVE_ORIGINAL_API_UNAVAILABLE_HOLD",
                      error_type=type(exc).__name__,**evidence)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    record=acquire()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.is_symlink():raise SystemExit("OUTPUT_SYMLINK")
    raw=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode()
    with args.out.open("xb") as f:
        f.write(raw);f.flush()
        import os
        os.fsync(f.fileno())
    if args.out.read_bytes()!=raw:raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD" else 1

if __name__=="__main__":
    raise SystemExit(main())
