import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from witness import Enrollment, Claim, canonical, verify

DIGEST=hashlib.sha256(b"simulated original ZIP").hexdigest()
HEAD=hashlib.sha256(b"first head").hexdigest()
FORK=hashlib.sha256(b"conflicting head").hexdigest()
ARTIFACT=15633242795
ZERO="0"*64

class WitnessTests(unittest.TestCase):
    def setUp(self):
        self.k1=Ed25519PrivateKey.generate()
        self.k2=Ed25519PrivateKey.generate()
        self.a=Enrollment("a","keeper-a.example","key-a",self.k1.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),1,ZERO)
        self.b=Enrollment("b","keeper-b.example","key-b",self.k2.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),1,ZERO)
        self.claims=[self.claim(self.a,self.k1,HEAD),self.claim(self.b,self.k2,HEAD)]
    def claim(self,enrollment,key,head):
        c=Claim(enrollment.witness_id,enrollment.custody_domain,enrollment.key_id,enrollment.epoch,ARTIFACT,DIGEST,head,b"")
        return dataclasses.replace(c,signature=key.sign(canonical(c.payload())))
    def check(self,enrollments=None,claims=None,expected=None,**kwargs):
        r=verify([self.a,self.b] if enrollments is None else enrollments,
                 self.claims if claims is None else claims,
                 original_artifact_id=ARTIFACT,original_zip_sha256=DIGEST,**kwargs)
        self.assertEqual(r["authority"],"HOLD")
        self.assertEqual(r["accepted_witnesses"],0)
        for f in ("out_of_band_enrollment_verified","external_retention_verified",
                  "independent_custody_verified","recovery_authorized","historical_repair_authorized"):
            self.assertFalse(r[f])
        if expected is not None:
            self.assertEqual(r["classification"],expected)
        return r
    def test_two_signers_agree_still_hold(self):
        self.check(expected="SIGNED_WITNESS_AGREEMENT_CUSTODY_UNPROVEN_HOLD")
    def test_zero_enrollments(self):
        self.check(enrollments=[],expected="MISSING_WITNESS_EVIDENCE_HOLD")
    def test_zero_claims(self):
        self.check(claims=[],expected="MISSING_WITNESS_EVIDENCE_HOLD")
    def test_record_capacity(self):
        self.check(max_records=1,expected="CAPACITY_OR_TYPE_HOLD")
    def test_bad_enrollment_key(self):
        self.check(enrollments=[dataclasses.replace(self.a,public_key=b"bad"),self.b],expected="INVALID_ENROLLMENT_HOLD")
    def test_same_provider(self):
        self.check(enrollments=[dataclasses.replace(self.a,custody_domain="github.com"),self.b],expected="SAME_PROVIDER_ENROLLMENT_HOLD")
    def test_bad_genesis(self):
        self.check(enrollments=[dataclasses.replace(self.a,prior_enrollment_sha256="1"*64),self.b],expected="ENROLLMENT_ANCESTRY_FORK_HOLD")
    def test_epoch_gap(self):
        self.check(enrollments=[dataclasses.replace(self.a,epoch=2),self.b],expected="ENROLLMENT_ANCESTRY_FORK_HOLD")
    def test_duplicate_enrollment(self):
        self.check(enrollments=[self.a,self.a,self.b],expected="ENROLLMENT_ANCESTRY_FORK_HOLD")
    def test_wrong_claim_signer(self):
        self.check(claims=[dataclasses.replace(self.claims[0],key_id="other"),self.claims[1]],expected="UNENROLLED_SIGNER_HOLD")
    def test_signature_tamper(self):
        self.check(claims=[dataclasses.replace(self.claims[0],signature=b"bad"),self.claims[1]],expected="INVALID_WITNESS_SIGNATURE_HOLD")
    def test_original_identity_fork(self):
        self.check(claims=[dataclasses.replace(self.claims[0],original_artifact_id=42),self.claims[1]],expected="ORIGINAL_HISTORY_FORK_HOLD")
    def test_original_digest_fork(self):
        self.check(claims=[dataclasses.replace(self.claims[0],original_zip_sha256=FORK),self.claims[1]],expected="ORIGINAL_HISTORY_FORK_HOLD")
    def test_malformed_head(self):
        self.check(claims=[dataclasses.replace(self.claims[0],receipt_head_sha256="bad"),self.claims[1]],expected="INVALID_CLAIM_HOLD")
    def test_cross_custodian_conflict(self):
        r=self.check(claims=[self.claims[0],self.claim(self.b,self.k2,FORK)],expected="CROSS_CUSTODIAN_CONFLICT_HOLD")
        self.assertTrue(r["equivocation_detected"])
    def test_same_witness_two_heads(self):
        r=self.check(claims=[self.claims[0],self.claim(self.a,self.k1,FORK)],expected="CROSS_EPOCH_EQUIVOCATION_HOLD")
        self.assertTrue(r["equivocation_detected"])
    def test_changed_signed_head_without_resigning(self):
        self.check(claims=[dataclasses.replace(self.claims[0],receipt_head_sha256=FORK)],expected="INVALID_WITNESS_SIGNATURE_HOLD")
    def test_valid_key_succession(self):
        successor=Enrollment("a","keeper-a.example","key-a2",
            self.k2.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),2,self.a.commitment())
        second=self.claim(successor,self.k2,HEAD)
        self.check(enrollments=[self.a,self.b,successor],claims=[self.claims[0],second,self.claims[1]],
                   expected="SIGNED_WITNESS_AGREEMENT_CUSTODY_UNPROVEN_HOLD")
    def test_key_succession_wrong_parent(self):
        successor=Enrollment("a","keeper-a.example","key-a2",
            self.k2.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),2,FORK)
        self.check(enrollments=[self.a,self.b,successor],expected="ENROLLMENT_ANCESTRY_FORK_HOLD")
    def test_key_succession_domain_change(self):
        successor=Enrollment("a","keeper-new.example","key-a2",
            self.k2.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),2,self.a.commitment())
        self.check(enrollments=[self.a,self.b,successor],expected="ENROLLMENT_ANCESTRY_FORK_HOLD")
    def test_key_succession_fork_head(self):
        successor=Enrollment("a","keeper-a.example","key-a2",
            self.k2.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),2,self.a.commitment())
        fork=self.claim(successor,self.k2,FORK)
        self.check(enrollments=[self.a,self.b,successor],claims=[self.claims[0],fork],
                   expected="CROSS_EPOCH_EQUIVOCATION_HOLD")
    def test_invalid_original_rejected(self):
        with self.assertRaises(ValueError):
            verify([self.a],self.claims,original_artifact_id=0,original_zip_sha256=DIGEST)
    def test_deterministic(self):
        self.assertEqual(self.check(),self.check())

if __name__=="__main__":
    unittest.main()
