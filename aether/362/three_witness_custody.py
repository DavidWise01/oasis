#!/usr/bin/env python3
"""AETHER-362-RS: offline three-witness equivocation and coordinated-repin probe.

This is a synthetically pinned roster, NOT evidence of independently operated
custodians or trusted historical timestamps. Operational authority always HOLD.
"""
import base64, hashlib, json, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.exceptions import InvalidSignature

SCHEMA="AETHER-362/witness-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "independent_custody_verified":False,
      "trusted_historical_time_verified":False,
      "historical_finality_verified":False}
def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()
def sha(obj):
    return hashlib.sha256(canon(obj)).hexdigest()
def digest(s):
    return hashlib.sha256(s).hexdigest()
def check(ok,reason):
    if not ok: raise ValueError(reason)
def h64(s):
    return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None
def signed_body(receipt):
    return {k:v for k,v in receipt.items() if k!="signature_b64"}
def check_roster(roster, frozen_sha):
    check(isinstance(roster,dict) and set(roster)=={"schema","witnesses","quorum"}, "ROSTER_SCHEMA")
    check(roster["schema"]=="AETHER-362/roster-v1" and roster["quorum"]==2, "ROSTER_POLICY")
    witnesses=roster["witnesses"]
    check(isinstance(witnesses,list) and len(witnesses)==3, "THREE_WITNESSES_REQUIRED")
    ids=set();keys=set()
    for w in witnesses:
        check(isinstance(w,dict) and set(w)=={"id","public_pem","key_sha256"}, "WITNESS_SCHEMA")
        check(isinstance(w["id"],str) and re.fullmatch("[a-z][a-z0-9-]{2,31}",w["id"]) is not None, "WITNESS_ID")
        check(w["id"] not in ids, "REUSED_WITNESS_ID");ids.add(w["id"])
        check(isinstance(w["public_pem"],str) and digest(w["public_pem"].encode())==w["key_sha256"],"WITNESS_KEY_PIN")
        try: key=load_pem_public_key(w["public_pem"].encode())
        except (ValueError,TypeError) as e: raise ValueError("BAD_WITNESS_KEY") from e
        check(isinstance(key,Ed25519PublicKey), "WRONG_KEY_TYPE")
        check(w["key_sha256"] not in keys, "REUSED_WITNESS_KEY");keys.add(w["key_sha256"])
    check(h64(frozen_sha) and sha(roster)==frozen_sha, "FROZEN_ROSTER_PIN_CHANGED")
    return {w["id"]:w for w in witnesses}
def check_receipt(receipt,witness,history_sha,epoch):
    check(isinstance(receipt,dict) and set(receipt)=={
        "schema","witness_id","history_sha256","epoch","observed_utc_claim","signature_b64"}, "RECEIPT_SCHEMA")
    check(receipt["schema"]==SCHEMA and receipt["witness_id"]==witness["id"], "RECEIPT_WITNESS")
    check(h64(receipt["history_sha256"]) and isinstance(receipt["epoch"],int)
          and not isinstance(receipt["epoch"],bool) and receipt["epoch"]>=0,"RECEIPT_FIELDS")
    check(isinstance(receipt["observed_utc_claim"],str) and
          re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",receipt["observed_utc_claim"]) is not None,"TIME_CLAIM_FORMAT")
    try:
        sig=base64.b64decode(receipt["signature_b64"],validate=True)
        key=load_pem_public_key(witness["public_pem"].encode())
        key.verify(sig,canon(signed_body(receipt)))
    except (ValueError,TypeError,InvalidSignature) as e:
        raise ValueError("WITNESS_SIGNATURE_INVALID") from e
    check(receipt["epoch"]==epoch,"EPOCH_MISMATCH")
    return receipt["history_sha256"]==history_sha
def inspect(roster,frozen_sha,history_sha,epoch,receipts):
    witnesses=check_roster(roster,frozen_sha)
    check(h64(history_sha) and isinstance(epoch,int) and not isinstance(epoch,bool) and epoch>=0,"HISTORY_OR_EPOCH")
    check(isinstance(receipts,list) and len(receipts)<=12,"RECEIPT_BATCH_BOUND")
    per_witness={};invalid=[];forks=set()
    for idx,r in enumerate(receipts):
        try:
            check(isinstance(r,dict) and r.get("witness_id") in witnesses, "UNKNOWN_WITNESS")
            w=r["witness_id"]
            check_receipt(r,witnesses[w],history_sha,epoch)
            per_witness.setdefault(w,set()).add(r["history_sha256"])
        except (ValueError,KeyError) as e: invalid.append({"index":idx,"reason":str(e)})
    for values in per_witness.values():
        if len(values)>1:forks.update(values)
    counts={}
    for w,values in per_witness.items():
        if len(values)==1:
            d=next(iter(values));counts[d]=counts.get(d,0)+1
    agreed=counts.get(history_sha,0)
    conflicting=any(d!=history_sha for d in counts)
    passed=agreed>=2 and not forks and not conflicting and not invalid
    return {**HOLD,"roster_pin_matches":True,"distinct_witness_keys":3,
            "validated_witnesses":len(per_witness),"matching_witnesses":agreed,
            "quorum_synthetic":passed,"fork_detected":bool(forks),
            "conflicting_history_detected":conflicting,
            "invalid_receipts":invalid,"classification":
            "SYNTHETIC_QUORUM_HOLD" if passed else "QUARANTINE_HOLD",
            "reason":"No authenticated external custody, immutable publication or trusted time"}
def coordinated_repin(roster,frozen_sha,original_sha,rewritten_sha,epoch,receipts):
    check(original_sha!=rewritten_sha and h64(original_sha) and h64(rewritten_sha),"NO_REWRITE")
    old=inspect(roster,frozen_sha,original_sha,epoch,receipts)
    new=inspect(roster,frozen_sha,rewritten_sha,epoch,receipts)
    return {**HOLD,"fixed_roster_detected_rewrite":
            old["quorum_synthetic"] and not new["quorum_synthetic"],
            "original":old,"rewrite":new}
