import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from frozen import FrozenHead, freeze, verify
from lifecycle import Enrollment, Claim, Revocation, canonical, ZERO

ARTIFACT=15633242795
ZIP=hashlib.sha256(b"synthetic zip bytes").hexdigest()
HEAD=hashlib.sha256(b"head alpha").hexdigest()
FORK=hashlib.sha256(b"head beta").hexdigest()

class FrozenHistoryTests(unittest.TestCase):
    def setUp(self):
        self.k1=Ed25519PrivateKey.generate()
        self.k2=Ed25519PrivateKey.generate()
        self.k3=Ed25519PrivateKey.generate()
        self.a=Enrollment("a","keeper-a.example",1,"a1",self.pub(self.k1),ZERO)
        self.b=Enrollment("b","keeper-b.example",1,"b1",self.pub(self.k2),ZERO)
        self.ca=self.claim(self.a,self.k1,HEAD)
        self.cb=self.claim(self.b,self.k2,HEAD)
        self.rev=self.revoke(self.a,self.k1)
        self.base=[self.a,self.b,self.ca,self.cb,self.rev]
        self.frozen=self.freeze(self.base)
    def pub(self,key):
        return key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
    def sign(self,event,key):
        return dataclasses.replace(event,signature=key.sign(canonical({
            "protocol":"AETHER-475-v1","payload":event.payload()})))
    def claim(self,e,key,head):
        return self.sign(Claim(e.witness,e.epoch,e.key_id,ARTIFACT,ZIP,head,b""),key)
    def revoke(self,e,key):
        return self.sign(Revocation(e.witness,e.epoch,e.key_id,"retired",b""),key)
    def freeze(self,events):
        return freeze(events,original_artifact_id=ARTIFACT,original_sha256=ZIP)
    def verdict(self,events=None,frozen=None,expected=None,maximum=1024):
        r=verify(self.base if events is None else events,
            self.frozen if frozen is None else frozen,
            original_artifact_id=ARTIFACT,original_sha256=ZIP,maximum=maximum)
        self.assertEqual(r["authority"],"HOLD")
        self.assertEqual(r["accepted_witnesses"],0)
        for key in ("external_anchor_independently_verified",
                    "external_readback_performed","independent_custody_verified",
                    "historical_repair_authorized","recovery_authorized"):
            self.assertFalse(r[key])
        if expected:
            self.assertEqual(r["classification"],expected)
        return r
    def test_frozen_prefix_consistent_hold(self):
        self.verdict(expected="FROZEN_PREFIX_RECONCILED_EXTERNAL_CUSTODY_UNPROVEN_HOLD")
    def test_absent_anchor(self):
        r=verify(self.base,None,original_artifact_id=ARTIFACT,original_sha256=ZIP)
        self.assertEqual(r["classification"],"FROZEN_HEAD_MISSING_HOLD")
    def test_truncated_ledger(self):
        self.verdict(events=self.base[:-1],expected="HISTORICAL_TRUNCATION_HOLD")
    def test_empty_history(self):
        self.verdict(events=[],expected="HISTORICAL_TRUNCATION_HOLD")
    def test_reordered_revocation(self):
        history=[self.a,self.b,self.ca,self.rev,self.cb]
        self.verdict(events=history,expected="FROZEN_ANCESTRY_OR_OMISSION_FORK_HOLD")
    def test_omitted_prior_claim_with_replacement(self):
        history=[self.a,self.b,self.ca,self.rev,self.rev]
        self.verdict(events=history,expected="FROZEN_PREFIX_INVALID_HOLD")
    def test_altered_claim(self):
        self.verdict(events=[self.a,self.b,self.ca,
                     dataclasses.replace(self.cb,signature=b"bad"),self.rev],
                     expected="FROZEN_PREFIX_INVALID_HOLD")
    def test_forged_head(self):
        self.verdict(frozen=dataclasses.replace(self.frozen,event_head_sha256=FORK),
                     expected="FROZEN_ANCESTRY_OR_OMISSION_FORK_HOLD")
    def test_bad_retirement_digest(self):
        self.verdict(frozen=dataclasses.replace(self.frozen,retired_keys_sha256=FORK),
                     expected="FROZEN_ANCESTRY_OR_OMISSION_FORK_HOLD")
    def test_bad_conflict_digest(self):
        self.verdict(frozen=dataclasses.replace(self.frozen,conflicts_sha256=FORK),
                     expected="FROZEN_ANCESTRY_OR_OMISSION_FORK_HOLD")
    def test_malformed_frozen_head(self):
        self.verdict(frozen=dataclasses.replace(self.frozen,event_head_sha256="bad"),
                     expected="MALFORMED_FROZEN_HEAD_HOLD")
    def test_zero_count_anchor(self):
        self.verdict(frozen=dataclasses.replace(self.frozen,event_count=0),
                     expected="MALFORMED_FROZEN_HEAD_HOLD")
    def test_bounded_ceiling(self):
        self.verdict(maximum=1,expected="EVENT_CAPACITY_OR_TYPE_HOLD")
    def test_safe_succession_append(self):
        successor=Enrollment("a","keeper-a.example",2,"a2",self.pub(self.k3),self.a.commitment())
        history=self.base+[successor,self.claim(successor,self.k3,HEAD)]
        self.verdict(events=history,expected="FROZEN_PREFIX_RECONCILED_EXTERNAL_CUSTODY_UNPROVEN_HOLD")
    def test_old_key_replay_post_freeze(self):
        self.verdict(events=self.base+[self.ca],
                     expected="POST_FREEZE_REVOCATION_OR_EVENT_FORK_HOLD")
    def test_new_key_conflict_persistently_visible(self):
        successor=Enrollment("a","keeper-a.example",2,"a2",self.pub(self.k3),self.a.commitment())
        history=self.base+[successor,self.claim(successor,self.k3,FORK)]
        outcome=self.verdict(events=history,expected="FROZEN_PREFIX_RECONCILED_EXTERNAL_CUSTODY_UNPROVEN_HOLD")
        self.assertEqual(outcome["prefix_events_verified"],len(self.base))
    def test_frozen_prefix_preserves_old_conflict(self):
        conflicting=[self.a,self.ca,self.claim(self.a,self.k1,FORK)]
        anchor=self.freeze(conflicting)
        self.assertEqual(len(self.verdict(events=conflicting,frozen=anchor,
            expected="FROZEN_PREFIX_RECONCILED_EXTERNAL_CUSTODY_UNPROVEN_HOLD")["retained_prior_conflicts"]),1)
    def test_omitted_conflict_record_refused(self):
        conflicting=[self.a,self.ca,self.claim(self.a,self.k1,FORK)]
        anchor=self.freeze(conflicting)
        changed=[self.a,self.ca,self.claim(self.a,self.k1,HEAD)]
        self.verdict(events=changed,frozen=anchor,expected="FROZEN_ANCESTRY_OR_OMISSION_FORK_HOLD")
    def test_frozen_head_identity_not_authenticated(self):
        changed=dataclasses.replace(self.frozen,claimed_custodian="unknown other")
        self.verdict(frozen=changed,expected="FROZEN_PREFIX_RECONCILED_EXTERNAL_CUSTODY_UNPROVEN_HOLD")
    def test_invalid_frozen_domain(self):
        self.verdict(frozen=dataclasses.replace(self.frozen,claimed_domain=""),
                     expected="MALFORMED_FROZEN_HEAD_HOLD")
    def test_repeated_exact_result(self):
        self.assertEqual(self.verdict(),self.verdict())
    def test_freeze_invalid_history_rejected(self):
        with self.assertRaises(ValueError):
            self.freeze([self.a,self.ca,self.ca, self.rev,self.ca])
    def test_freeze_empty_rejected(self):
        with self.assertRaises(ValueError):
            self.freeze([])

if __name__=="__main__":
    unittest.main()
