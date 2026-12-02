import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from lifecycle import Enrollment, Claim, Revocation, canonical, qualify, ZERO

ORIGINAL_ID=15633242795
ZIP=hashlib.sha256(b"synthetic original ZIP fixture").hexdigest()
HEAD=hashlib.sha256(b"historical checkpoint head").hexdigest()
FORK=hashlib.sha256(b"conflicting head").hexdigest()

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
        self.a=self.enroll("a","external-a.example",1,"a1",self.keys[0],ZERO)
        self.b=self.enroll("b","external-b.example",1,"b1",self.keys[1],ZERO)
        self.ca=self.claim(self.a,self.keys[0],HEAD)
        self.cb=self.claim(self.b,self.keys[1],HEAD)
    def enroll(self,w,d,e,k,key,parent):
        return Enrollment(w,d,e,k,key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),parent)
    def sign(self,event,key):
        s=key.sign(canonical({"protocol":"AETHER-475-v1","payload":event.payload()}))
        return dataclasses.replace(event,signature=s)
    def claim(self,enrollment,key,head):
        return self.sign(Claim(enrollment.witness,enrollment.epoch,enrollment.key_id,ORIGINAL_ID,ZIP,head,b""),key)
    def revoke(self,enrollment,key,reason="retired"):
        return self.sign(Revocation(enrollment.witness,enrollment.epoch,enrollment.key_id,reason,b""),key)
    def verify(self,events=None,expected=None,**kw):
        outcome=qualify([self.a,self.b,self.ca,self.cb] if events is None else events,
                        original_artifact_id=ORIGINAL_ID,original_sha256=ZIP,**kw)
        self.assertEqual(outcome["authority"],"HOLD")
        self.assertEqual(outcome["accepted_witnesses"],0)
        self.assertFalse(outcome["external_custody_verified"])
        self.assertFalse(outcome["recovery_authorized"])
        self.assertFalse(outcome["historical_repair_authorized"])
        if expected:
            self.assertEqual(outcome["classification"],expected)
        return outcome
    def test_valid_history_hold(self):
        self.verify(expected="SIGNED_HISTORY_CUSTODY_UNPROVEN_HOLD")
    def test_absent(self):
        self.verify([],expected="NO_EVENTS_HOLD")
    def test_capacity(self):
        self.verify(max([]) if False else [self.a,self.ca],ceiling=1,expected="INVALID_LEDGER_CAPACITY_HOLD")
    def test_invalid_enrollment(self):
        self.verify([dataclasses.replace(self.a,public_key=b"bad")],expected="INVALID_ENROLLMENT_HOLD")
    def test_same_provider(self):
        self.verify([dataclasses.replace(self.a,domain="github.com")],expected="SAME_PROVIDER_HOLD")
    def test_bad_genesis(self):
        self.verify([dataclasses.replace(self.a,previous_enrollment=FORK)],expected="ENROLLMENT_ANCESTRY_FORK_HOLD")
    def test_unknown_signer(self):
        self.verify([self.ca],expected="UNKNOWN_SIGNING_EPOCH_HOLD")
    def test_bad_claim_signature(self):
        self.verify([self.a,dataclasses.replace(self.ca,signature=b"invalid")],expected="INVALID_EVENT_SIGNATURE_HOLD")
    def test_bad_original(self):
        self.verify([self.a,dataclasses.replace(self.ca,original_sha256=FORK)],expected="ORIGINAL_OR_HEAD_FORK_HOLD")
    def test_bad_head(self):
        self.verify([self.a,dataclasses.replace(self.ca,head_sha256="bad")],expected="ORIGINAL_OR_HEAD_FORK_HOLD")
    def test_signed_revocation(self):
        out=self.verify([self.a,self.ca,self.revoke(self.a,self.keys[0])],
                        expected="SIGNED_HISTORY_CUSTODY_UNPROVEN_HOLD")
        self.assertEqual(len(out["retired_keys"]),1)
    def test_reuse_after_retirement(self):
        self.verify([self.a,self.ca,self.revoke(self.a,self.keys[0]),self.ca],
                    expected="REVOKED_KEY_REUSE_HOLD")
    def test_unsigned_retirement(self):
        self.verify([self.a,dataclasses.replace(self.revoke(self.a,self.keys[0]),signature=b"bad")],
                    expected="INVALID_EVENT_SIGNATURE_HOLD")
    def test_empty_retirement_reason(self):
        self.verify([self.a,self.revoke(self.a,self.keys[0],reason="")],
                    expected="INVALID_REVOCATION_REASON_HOLD")
    def test_successor_without_retirement(self):
        successor=self.enroll("a","external-a.example",2,"a2",self.keys[2],self.a.commitment())
        self.verify([self.a,successor],expected="UNAUTHORIZED_SUCCESSION_HOLD")
    def test_successor_bad_parent(self):
        successor=self.enroll("a","external-a.example",2,"a2",self.keys[2],FORK)
        self.verify([self.a,self.revoke(self.a,self.keys[0]),successor],
                    expected="UNAUTHORIZED_SUCCESSION_HOLD")
    def test_successor_changed_domain(self):
        successor=self.enroll("a","other.example",2,"a2",self.keys[2],self.a.commitment())
        self.verify([self.a,self.revoke(self.a,self.keys[0]),successor],
                    expected="UNAUTHORIZED_SUCCESSION_HOLD")
    def test_retired_history_survives_succession(self):
        successor=self.enroll("a","external-a.example",2,"a2",self.keys[2],self.a.commitment())
        events=[self.a,self.ca,self.revoke(self.a,self.keys[0]),successor,
                self.claim(successor,self.keys[2],HEAD)]
        self.verify(events,expected="SIGNED_HISTORY_CUSTODY_UNPROVEN_HOLD")
    def test_conflict_after_key_change(self):
        successor=self.enroll("a","external-a.example",2,"a2",self.keys[2],self.a.commitment())
        events=[self.a,self.ca,self.revoke(self.a,self.keys[0]),successor,
                self.claim(successor,self.keys[2],FORK)]
        r=self.verify(events,expected="HISTORICAL_EQUIVOCATION_PRESERVED_HOLD")
        self.assertEqual(len(r["historical_conflicts"]),1)
        self.assertEqual(r["historical_conflicts"][0]["earlier_heads"],[HEAD])
    def test_conflicting_same_epoch(self):
        r=self.verify([self.a,self.ca,self.claim(self.a,self.keys[0],FORK)],
                      expected="HISTORICAL_EQUIVOCATION_PRESERVED_HOLD")
        self.assertEqual(len(r["historical_conflicts"]),1)
    def test_conflicting_two_witnesses(self):
        self.verify([self.a,self.b,self.ca,self.claim(self.b,self.keys[1],FORK)],
                    expected="CROSS_WITNESS_HEAD_CONFLICT_HOLD")
    def test_invalid_event(self):
        self.verify([self.a,"not-an-event"],expected="INVALID_EVENT_TYPE_HOLD")
    def test_duplicate_genesis(self):
        self.verify([self.a,self.a],expected="UNAUTHORIZED_SUCCESSION_HOLD")
    def test_deterministic_chain(self):
        self.assertEqual(self.verify()["ledger_head_sha256"],self.verify()["ledger_head_sha256"])
    def test_modified_signed_reason(self):
        rev=self.revoke(self.a,self.keys[0])
        self.verify([self.a,dataclasses.replace(rev,reason="different")],
                    expected="INVALID_EVENT_SIGNATURE_HOLD")
    def test_invalid_original_input(self):
        with self.assertRaises(ValueError):
            qualify([self.a],original_artifact_id=0,original_sha256=ZIP)
    def test_new_epoch_does_not_reauthorize_old_key(self):
        successor=self.enroll("a","external-a.example",2,"a2",self.keys[2],self.a.commitment())
        self.verify([self.a,self.revoke(self.a,self.keys[0]),successor,self.ca],
                    expected="REVOKED_KEY_REUSE_HOLD")

if __name__=="__main__":
    unittest.main()
