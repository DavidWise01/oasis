"""AETHER-448: bounded hosted source-discovery diagnostic; authority always HOLD."""
import argparse
import json
import os
import urllib.error
import urllib.request

API = "https://api.github.com/repos/DavidWise01/oasis/actions"
PIN = "e7f0fc8d282d493882e82d5f33af2f86cb04dd8c"
WORKFLOW = "aether445-diagnostic-receipt.yml"
JOB = "source-diagnostic-receipt"
ARTIFACT = "aether445-original444-diagnostic-receipt-hold"
HOLD = {"operational_authority":"HOLD","physical_act_allowed":False,
        "independent_custody_verified":False,"historical_finality_verified":False,
        "distinct_custody_domains":1}

class DiagnosticError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code=code

def classify_http(status):
    if status in (401,403): return "API_AUTHORIZATION_UNAVAILABLE_HOLD"
    if status == 404: return "API_RESOURCE_NOT_FOUND_HOLD"
    if status == 410: return "ARTIFACT_EXPIRED_OR_GONE_HOLD"
    if status == 429: return "API_RATE_LIMITED_HOLD"
    return "API_HTTP_UNAVAILABLE_HOLD"

def page_complete(page, key):
    return (type(page) is dict and type(page.get("total_count")) is int
            and type(page.get(key)) is list
            and len(page[key]) == page["total_count"] <= 100)

def singleton(rows, predicate, missing, multiple):
    matches=[r for r in rows if type(r) is dict and predicate(r)]
    if not matches: raise DiagnosticError(missing)
    if len(matches)!=1: raise DiagnosticError(multiple)
    return matches[0]

def get(path):
    if not path.startswith("/") or "://" in path:
        raise DiagnosticError("API_PATH_REJECTED_HOLD")
    headers={"Accept":"application/vnd.github+json",
             "User-Agent":"AETHER-448-RS",
             "X-GitHub-Api-Version":"2022-11-28"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
    req=urllib.request.Request(API+path,headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=15) as resp:
            raw=resp.read(1048577)
    except urllib.error.HTTPError as exc:
        raise DiagnosticError(classify_http(exc.code)) from None
    except (urllib.error.URLError,TimeoutError,OSError):
        raise DiagnosticError("API_TRANSPORT_UNAVAILABLE_HOLD") from None
    if not 0<len(raw)<=1048576:
        raise DiagnosticError("API_RESPONSE_BOUND_HOLD")
    try: return json.loads(raw)
    except (ValueError,UnicodeError):
        raise DiagnosticError("API_JSON_INVALID_HOLD") from None

def probe(api=get):
    trace=[]
    try:
        runs=api("/workflows/"+WORKFLOW+"/runs?head_sha="+PIN+"&per_page=100")
        if not page_complete(runs,"workflow_runs"):
            raise DiagnosticError("RUN_PAGE_INCOMPLETE_HOLD")
        run=singleton(runs["workflow_runs"],
                      lambda r:r.get("head_sha")==PIN and r.get("path") in (
                          ".github/workflows/"+WORKFLOW,
                          ".github/workflows/"+WORKFLOW+"@refs/heads/main"),
                      "PINNED_RUN_MISSING_HOLD","PINNED_RUN_AMBIGUOUS_HOLD")
        rid=run.get("id")
        if type(rid) is not int or rid<=0:
            raise DiagnosticError("RUN_ID_INVALID_HOLD")
        trace.append("PINNED_RUN_METADATA_FOUND")
        detail=api("/runs/"+str(rid))
        attempt=detail.get("run_attempt")
        if type(attempt) is not int or attempt<=0 or detail.get("head_sha")!=PIN:
            raise DiagnosticError("RUN_IDENTITY_FORK_HOLD")
        jobs=api("/runs/"+str(rid)+"/attempts/"+str(attempt)+"/jobs?per_page=100")
        if not page_complete(jobs,"jobs"):
            raise DiagnosticError("JOB_PAGE_INCOMPLETE_HOLD")
        job=singleton(jobs["jobs"],lambda j:j.get("name")==JOB and
                      j.get("run_id")==rid and j.get("run_attempt")==attempt,
                      "PINNED_JOB_MISSING_HOLD","PINNED_JOB_AMBIGUOUS_HOLD")
        trace.append("ATTEMPT_JOB_METADATA_FOUND")
        arts=api("/runs/"+str(rid)+"/artifacts?per_page=100")
        if not page_complete(arts,"artifacts"):
            raise DiagnosticError("ARTIFACT_PAGE_INCOMPLETE_HOLD")
        art=singleton(arts["artifacts"],lambda a:a.get("name")==ARTIFACT and
                      type(a.get("workflow_run")) is dict and
                      a["workflow_run"].get("id")==rid,
                      "PINNED_ARTIFACT_MISSING_HOLD","PINNED_ARTIFACT_AMBIGUOUS_HOLD")
        if art.get("expired") is True:
            raise DiagnosticError("PINNED_ARTIFACT_EXPIRED_HOLD")
        if art.get("expired") is not False:
            raise DiagnosticError("ARTIFACT_EXPIRY_UNVERIFIED_HOLD")
        trace.append("ARTIFACT_METADATA_FOUND_BYTES_UNREAD")
        return {**HOLD,"classification":"ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD",
                "run_445_id":rid,"run_445_attempt":attempt,
                "job_445_id":job.get("id"),"artifact_445_id":art.get("id"),
                "trace":trace}
    except DiagnosticError as exc:
        return {**HOLD,"classification":exc.code,"trace":trace}
    except (KeyError,TypeError,AttributeError,ValueError):
        return {**HOLD,"classification":"API_SCHEMA_INVALID_HOLD","trace":trace}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",required=True)
    args=p.parse_args()
    result=probe()
    from pathlib import Path
    path=Path(args.out)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink(): raise SystemExit("OUTPUT_SYMLINK")
    with path.open("x",encoding="utf-8") as f:
        json.dump(result,f,sort_keys=True,separators=(",",":"))
        f.write("\n")
    print(result["classification"])
    return 0 if result["classification"]=="ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD" else 1

if __name__=="__main__":
    raise SystemExit(main())
