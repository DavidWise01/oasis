"""AETHER-378-RS: reproducible archived evidence packet, offline HOLD."""
import base64, hashlib, json, re
from datetime import datetime, timezone

HOLD = {"operational_authority":"HOLD", "physical_act_allowed":False,
        "physical_qualification_percent":0, "independent_custody_verified":False,
        "trusted_timestamp_verified":False, "historical_finality_verified":False}
def canonical(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def digest(x): return hashlib.sha256(x).hexdigest()
def sha(x): return digest(canonical(x))
def require(ok,reason):
    if not ok: raise ValueError(reason)
def exact(x,keys,reason): require(isinstance(x,dict) and set(x)==set(keys),reason)
def h64(x): return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) is not None
def timeclaim(x):
    require(isinstance(x,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",x) is not None,"TIME_FORMAT")
    try: return datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as e: raise ValueError("INVALID_CALENDAR") from e
def decode(x,cap):
    require(isinstance(x,str) and len(x)<=4*((cap+2)//3),"BYTE_BOUND")
    try: body=base64.b64decode(x,validate=True)
    except (TypeError,ValueError) as e: raise ValueError("INVALID_BASE64") from e
    require(len(body)<=cap and base64.b64encode(body).decode("ascii")==x,"NONCANONICAL_BASE64")
    return body
def verify(anchor,frozen_anchor_hash,event,packets):
    exact(anchor,{"schema","checkpoint_sha256","event_sha256","source_ids","max_bytes"},"ANCHOR_SCHEMA")
    require(anchor["schema"]=="AETHER-378/anchor-v1" and h64(frozen_anchor_hash)
            and sha(anchor)==frozen_anchor_hash,"FROZEN_ANCHOR_CHANGED")
    require(h64(anchor["checkpoint_sha256"]) and h64(anchor["event_sha256"]),"ANCHOR_DIGEST")
    require(type(anchor["max_bytes"]) is int and 1<=anchor["max_bytes"]<=65536,"SIZE_BOUND")
    ids=anchor["source_ids"]
    require(isinstance(ids,list) and len(ids)==3 and len(set(ids))==3 and
            all(isinstance(i,str) and re.fullmatch("[a-z][a-z0-9-]{2,31}",i) for i in ids),"SOURCE_ROSTER")
    exact(event,{"schema","event_id","event_utc_claim","checkpoint_sha256"},"EVENT_SCHEMA")
    require(event["schema"]=="AETHER-378/event-v1" and sha(event)==anchor["event_sha256"]
            and event["checkpoint_sha256"]==anchor["checkpoint_sha256"],"EVENT_PIN_CHANGED")
    require(isinstance(event["event_id"],str) and len(event["event_id"])>=4,"EVENT_ID")
    cutoff=timeclaim(event["event_utc_claim"])
    require(isinstance(packets,list) and len(packets)==3,"PACKET_COUNT")
    seen=set();bytes_seen=None;receipt_hashes=set()
    for p in packets:
        exact(p,{"schema","source_id","archive_record_id","original_url","capture_b64",
                 "capture_sha256","archived_utc_claim","retrieved_utc_claim",
                 "receipt_sha256","transport_method_claim"},"PACKET_SCHEMA")
        require(p["schema"]=="AETHER-378/packet-v1","PACKET_VERSION")
        source=p["source_id"]
        require(source in ids and source not in seen,"DUPLICATE_OR_UNKNOWN_SOURCE")
        seen.add(source)
        require(isinstance(p["archive_record_id"],str) and len(p["archive_record_id"])>=6,
                "ARCHIVE_RECORD_ID")
        url=p["original_url"]
        require(isinstance(url,str) and url.startswith("https://") and len(url)<=2048
                and "@" not in url and "#" not in url,"URL_CLAIM_FORMAT")
        b=decode(p["capture_b64"],anchor["max_bytes"])
        require(digest(b)==p["capture_sha256"]==anchor["checkpoint_sha256"],"CAPTURE_HASH_MISMATCH")
        if bytes_seen is None: bytes_seen=b
        require(bytes_seen==b,"CROSS_CAPTURE_FORK")
        a=timeclaim(p["archived_utc_claim"]);r=timeclaim(p["retrieved_utc_claim"])
        require(a<cutoff and a<=r,"CLAIMED_TIME_ORDER")
        require(h64(p["receipt_sha256"]),"RECEIPT_FORMAT")
        require(p["receipt_sha256"] not in receipt_hashes,"DUPLICATED_RECEIPT_DIGEST")
        receipt_hashes.add(p["receipt_sha256"])
        require(p["transport_method_claim"] in ("SYSTEM_CA_HTTPS","OFFLINE_EXPORT"),
                "TRANSPORT_CLAIM")
    return {**HOLD,"classification":"OFFLINE_PACKET_REPRODUCIBLE_HOLD",
            "packet_agreement":True,"matching_packet_count":3,
            "reasons":["ARCHIVE_IDENTIFIERS_ARE_UNAUTHENTICATED_CLAIMS",
                       "HISTORICAL_TIMES_ARE_CALLER_SUPPLIED",
                       "EXTERNAL_ANCHOR_PROVENANCE_UNVERIFIED"]}
def assess(*args):
    try:return verify(*args)
    except (ValueError,TypeError,KeyError) as e:
        return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
