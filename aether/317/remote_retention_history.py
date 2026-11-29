#!/usr/bin/env python3
"""AETHER-317-RS: two-window remote custody retention and historic event pins.

Read-only HTTPS collector with exact-byte observation, signed AETHER-316
receipt, pinned historical AWS event statements, and append-only SQLite chain.
No external provider/custodian independence or elapsed time claimed.
"""
import argparse,base64,json,re,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"264"),str(ROOT/"294"),str(ROOT/"316")]
from acquisition import acquire,validate_url
from live_provider_capture import observation
from external_cli_custody import (check_receipt,historical_coverage,validate_plan as validate316,
                                   canonical,sha,raw_hash)
SCHEMA="AETHER-317/retained-custody-v1";ZERO="0"*64
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_remote_custody_verified":False,
      "aws_historical_configuration_authenticated":False,
      "externally_authenticated_highwater_verified":False,
      "authenticated_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def exact(obj,fields,reason):
    if not isinstance(obj,dict) or set(obj)!=set(fields):fail(reason)
def hash64(v):return isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) is not None
def valid_url(url):
    from urllib.parse import urlsplit
    if not isinstance(url,str):fail("URL_INVALID")
    host=urlsplit(url).hostname
    if not host:fail("HOST_MISSING")
    return validate_url(url,[host])[0]
def validate_317(plan,pin,trust,trust_pin,source_plan,cli,history,receipt):
    exact(plan,{"schema","receipt_url","history_events_url",
                "receipt_raw_sha256","history_events_raw_sha256",
                "source_trust_sha256","cli_sha256","history_sha256",
                "expected_retention_version","expected_owner_claim",
                "expected_sequence","expected_highwater_head_sha256"},
          "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-317/plan-v1" or not hash64(pin) or sha(plan)!=pin:
        fail("PLAN_PIN_INVALID")
    validate316(trust,trust_pin)
    if (plan["source_trust_sha256"]!=trust_pin or
        plan["cli_sha256"]!=sha(cli) or plan["history_sha256"]!=sha(history)):
        fail("SOURCE_PINS_CHANGED")
    check_receipt(trust,trust_pin,cli,source_plan,history,receipt)
    historical_coverage(history,source_plan)
    for key in ("receipt_raw_sha256","history_events_raw_sha256","expected_highwater_head_sha256"):
        if not hash64(plan[key]):fail("HASH_PIN_INVALID:"+key)
    if (plan["receipt_raw_sha256"]!=sha(receipt) or
        plan["expected_highwater_head_sha256"]!=receipt["head_sha256"] or
        plan["expected_sequence"]!=receipt["sequence"]):
        fail("RECEIPT_HIGHWATER_CHANGED")
    if not isinstance(plan["expected_retention_version"],str) or not plan["expected_retention_version"]:
        fail("RETENTION_VERSION_MISSING")
    if not isinstance(plan["expected_owner_claim"],str) or not plan["expected_owner_claim"]:
        fail("OWNER_CLAIM_MISSING")
    for key in ("receipt_url","history_events_url"):valid_url(plan[key])
    if valid_url(plan["receipt_url"])==valid_url(plan["history_events_url"]):
        fail("RECEIPT_AND_HISTORY_SAME_HOST")
def history_events(raw,plan,history):
    if raw_hash(raw)!=plan["history_events_raw_sha256"]:
        fail("HISTORICAL_EVENT_BYTES_CHANGED")
    try:data=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise ValueError("HISTORICAL_EVENTS_INVALID") from exc
    if canonical(data)!=raw:fail("HISTORICAL_EVENTS_NOT_CANONICAL")
    exact(data,{"schema","trail_arn","period_config_hashes","claimed_event_ids",
                "source_controller_claim"},"EVENTS_SCHEMA_INVALID")
    if (data["schema"]!="AETHER-317/historical-events-v1" or
        data["trail_arn"]!=history["trail_arn"]):
        fail("HISTORICAL_EVENT_SCOPE_INVALID")
    if (not isinstance(data["period_config_hashes"],list) or
        data["period_config_hashes"]!=[p["config_sha256"] for p in history["periods"]]):
        fail("HISTORICAL_CONFIG_PIN_CHANGED")
    ids=data["claimed_event_ids"]
    if not isinstance(ids,list) or len(ids)!=len(set(ids)) or len(ids)>128 or not all(
         isinstance(x,str) and 8<=len(x)<=128 for x in ids):
        fail("HISTORICAL_EVENT_IDS_INVALID")
    if not isinstance(data["source_controller_claim"],str) or not data["source_controller_claim"]:
        fail("HISTORICAL_CONTROLLER_MISSING")
    return data
def validate_remote(raw,expected,kind):
    if not isinstance(raw,bytes) or not raw or len(raw)>65536 or raw_hash(raw)!=expected:
        fail("REMOTE_RETAINED_BYTES_CHANGED:"+kind)
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise ValueError("REMOTE_JSON_INVALID:"+kind) from exc
    if canonical(obj)!=raw:fail("REMOTE_NONCANONICAL:"+kind)
    return obj
def transport(url,collector):
    raw,obs=observation(collector(url,[valid_url(url)]),url)
    return raw,obs
def initialize(dbpath):
    db=sqlite3.connect(str(dbpath),timeout=10,isolation_level=None)
    try:
        db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS observation (seq INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,previous_head TEXT NOT NULL,head TEXT UNIQUE NOT NULL,plan_pin TEXT NOT NULL,record TEXT NOT NULL)")
        db.commit()
    except Exception:db.rollback();raise
    finally:db.close()
def capture(dbpath,plan,pin,trust,trust_pin,source_plan,cli,history,receipt,nonce,collector=acquire):
    validate_317(plan,pin,trust,trust_pin,source_plan,cli,history,receipt)
    if not isinstance(nonce,str) or not 16<=len(nonce)<=128:fail("WINDOW_NONCE_INVALID")
    initialize(dbpath)
    db=sqlite3.connect(str(dbpath),timeout=10,isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        prior=db.execute("SELECT seq,head,plan_pin FROM observation ORDER BY seq DESC LIMIT 1").fetchone()
        seq=prior[0]+1 if prior else 1
        if seq>2:fail("TWO_WINDOWS_ONLY")
        if prior and prior[2]!=pin:fail("WINDOW_PLAN_SUBSTITUTED")
        if db.execute("SELECT 1 FROM observation WHERE nonce=?",(nonce,)).fetchone():
            fail("WINDOW_NONCE_REPLAY")
        receipt_raw,receipt_obs=transport(plan["receipt_url"],collector)
        fetched_receipt=validate_remote(receipt_raw,plan["receipt_raw_sha256"],"receipt")
        if fetched_receipt!=receipt:fail("REMOTE_RECEIPT_REPLACED")
        event_raw,event_obs=transport(plan["history_events_url"],collector)
        validate_remote(event_raw,plan["history_events_raw_sha256"],"history")
        history_events(event_raw,plan,history)
        manifest={"schema":SCHEMA,"seq":seq,"nonce":nonce,
           "previous_head_sha256":prior[1] if prior else ZERO,"plan_sha256":pin,
           "receipt_sha256":sha(fetched_receipt),"event_sha256":raw_hash(event_raw),
           "receipt_observation":receipt_obs,"history_observation":event_obs,
           "retention_version_claim":plan["expected_retention_version"],
           "owner_claim":plan["expected_owner_claim"]}
        head=sha(manifest)
        db.execute("INSERT INTO observation VALUES (?,?,?,?,?,?)",
                   (seq,nonce,manifest["previous_head_sha256"],head,pin,canonical(manifest).decode()))
        db.commit()
        return {**HOLD,"window_sequence":seq,"head_sha256":head,
                "remote_bytes_and_signed_receipt_matched":True,
                "reasons":["TWO_SAME_BYTES_READBACKS_NOT_RETENTION_ENFORCEMENT",
                           "HISTORY_EVENTS_HAVE_DECLARED_NOT_AWS_AUTHENTICATED_ORIGIN",
                           "SEPARATE_HOSTS_NOT_SEPARATE_CUSTODIANS"]}
    except Exception:db.rollback();raise
    finally:db.close()
def audit(dbpath,plan,pin,trust,trust_pin,source_plan,cli,history,receipt,external_seq=None,external_head=None):
    validate_317(plan,pin,trust,trust_pin,source_plan,cli,history,receipt)
    db=sqlite3.connect(Path(dbpath).resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None)
    try:
        db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        rows=db.execute("SELECT seq,nonce,previous_head,head,plan_pin,record FROM observation ORDER BY seq").fetchall()
        db.commit()
    finally:db.close()
    faults=[];prev=ZERO;seen=set()
    for position,(seq,nonce,parent,head,stored_pin,text) in enumerate(rows,1):
        if seq!=position or parent!=prev or nonce in seen:faults.append("JOURNAL_CHAIN_OR_NONCE_INVALID")
        seen.add(nonce)
        try:
            m=json.loads(text)
            if canonical(m).decode()!=text or sha(m)!=head or m["schema"]!=SCHEMA:
                faults.append("JOURNAL_ROW_HASH_INVALID")
            if (m["seq"]!=seq or m["nonce"]!=nonce or m["previous_head_sha256"]!=parent or
                m["plan_sha256"]!=pin or stored_pin!=pin or
                m["receipt_sha256"]!=sha(receipt) or m["event_sha256"]!=plan["history_events_raw_sha256"] or
                m["retention_version_claim"]!=plan["expected_retention_version"] or
                m["owner_claim"]!=plan["expected_owner_claim"]):
                faults.append("JOURNAL_BINDING_INVALID")
            for field,url,kind,expected in (
                ("receipt_observation",plan["receipt_url"],"receipt",plan["receipt_raw_sha256"]),
                ("history_observation",plan["history_events_url"],"history",plan["history_events_raw_sha256"])):
                recovered,_=observation(m[field],url)
                obj=validate_remote(recovered,expected,kind)
                if kind=="receipt" and obj!=receipt:fail("RECEIPT_REPLACED")
                if kind=="history":history_events(recovered,plan,history)
        except (ValueError,TypeError,KeyError,UnicodeError):
            faults.append("RETAINED_OBSERVATION_INVALID")
        prev=head
    if len(rows)>2:faults.append("TOO_MANY_WINDOWS")
    if external_seq is not None or external_head is not None:
        if type(external_seq) is not int or external_seq<1 or not hash64(external_head):
            faults.append("EXTERNAL_HIGHWATER_PIN_INVALID")
        elif len(rows)<external_seq:faults.append("RETAINED_HIGHWATER_REMOVED")
        elif rows[external_seq-1][3]!=external_head:faults.append("RETAINED_HIGHWATER_CHANGED")
    faults.extend(["EXTERNAL_HIGHWATER_NOT_PROVEN_INDEPENDENT",
                   "LOCAL_DB_AND_PIN_CAN_ROLL_BACK_TOGETHER",
                   "PROVIDER_RETENTION_AND_ACCOUNT_AUTHORITY_UNVERIFIED"])
    return {**HOLD,"windows":len(rows),"head_sha256":prev,"reasons":sorted(set(faults))}
def main():
    p=argparse.ArgumentParser();subs=p.add_subparsers(dest="action",required=True)
    for kind in ("capture","audit"):
        x=subs.add_parser(kind)
        for name in ("plan","trust","source-plan","cli","history","receipt"):
            x.add_argument("--"+name,type=Path,required=True)
        x.add_argument("--plan-sha256",required=True);x.add_argument("--trust-sha256",required=True)
        x.add_argument("--db",type=Path,required=True)
        if kind=="capture":x.add_argument("--nonce",required=True)
        else:x.add_argument("--external-seq",type=int);x.add_argument("--external-head")
    a=p.parse_args()
    try:
        def read(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        args=(a.db,read("plan"),a.plan_sha256,read("trust"),a.trust_sha256,
              read("source-plan"),read("cli"),read("history"),read("receipt"))
        result=capture(*args,a.nonce) if a.action=="capture" else audit(*args,a.external_seq,a.external_head)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
