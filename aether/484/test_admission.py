import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from admission import Pin,Challenge,SignedReceipt,canonical,expected_head,qualify,ZERO

def h(x):return hashlib.sha256(x.encode()).hexdigest()

class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.key=Ed25519PrivateKey.generate()
        self.pin=Pin("keeper-b","keeper-b.example","key-b",
            self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
        self.ch=Challenge(15633242795,h("original ZIP"),h("nonce"),"challenge-id-12345678",1)
        self.good=self.make()
    def make(self,decision="ADMIT",sequence=1,predecessor=ZERO,**changes):
        r=SignedReceipt(self.pin.custodian,self.pin.domain,self.pin.key_id,
             self.ch.artifact_id,self.ch.original_sha256,self.ch.nonce_digest,
             self.ch.challenge_id,decision,sequence,predecessor,ZERO,b"")
        r=dataclasses.replace(r,**changes)
        r=dataclasses.replace(r,receipt_head=expected_head(r))
        return dataclasses.replace(r,signature=self.key.sign(canonical(r.payload())))
    def check(self,initial=None,later=None,expected="SIGNED_ADMISSION_RETAINED_CUSTODY_UNPROVEN_HOLD",pin=None,ch=None,admit=None,readback=None):
        first=self.good if initial is None else initial
        second=first if later is None else later
        result=qualify(self.ch if ch is None else ch,self.pin if pin is None else pin,
            admit=(lambda _: first) if admit is None else admit,
            readback=(lambda _:second) if readback is None else readback)
        self.assertEqual(result["classification"],expected)
        self.assertEqual(result["authority"],"HOLD")
        self.assertEqual(result["accepted_witnesses"],0)
        for f in ("actual_remote_acquisition","atomic_external_admission_verified",
                  "independent_retention_verified","independent_custody_verified",
                  "recovery_authorized","historical_repair_authorized"):
            self.assertFalse(result[f])
        return result
    def test_01_valid_mocked_admission(self):self.check()
    def test_02_unconfigured(self):
        self.assertEqual(qualify(self.ch,self.pin)["classification"],"EXTERNAL_API_UNCONFIGURED_HOLD")
    def test_03_signed_denial_retained(self):
        x=self.make(decision="DENY")
        self.check(initial=x,expected="SIGNED_DENIAL_RETAINED_CUSTODY_UNPROVEN_HOLD")
    def test_04_signature_forged(self):
        self.check(initial=dataclasses.replace(self.good,signature=b"bad"),expected="INVALID_RECEIPT_SIGNATURE_HOLD")
    def test_05_wrong_custodian(self):
        self.check(initial=self.make(custodian="other"),expected="SIGNED_CUSTODIAN_MISMATCH_HOLD")
    def test_06_wrong_domain(self):
        self.check(initial=self.make(domain="another.example"),expected="SIGNED_CUSTODIAN_MISMATCH_HOLD")
    def test_07_wrong_key_id(self):
        self.check(initial=self.make(key_id="other"),expected="SIGNED_CUSTODIAN_MISMATCH_HOLD")
    def test_08_wrong_original(self):
        self.check(initial=self.make(original_sha256=h("forged")),expected="ORIGINAL_COMMITMENT_FORK_HOLD")
    def test_09_wrong_artifact_id(self):
        self.check(initial=self.make(artifact_id=44),expected="ORIGINAL_COMMITMENT_FORK_HOLD")
    def test_10_nonce_substitution(self):
        self.check(initial=self.make(nonce_digest=h("stale")),expected="CHALLENGE_REPLAY_OR_SUBSTITUTION_HOLD")
    def test_11_challenge_replay(self):
        self.check(initial=self.make(challenge_id="old-challenge-id"),expected="CHALLENGE_REPLAY_OR_SUBSTITUTION_HOLD")
    def test_12_stale_sequence(self):
        self.check(ch=dataclasses.replace(self.ch,minimum_sequence=2),expected="RECEIPT_STRUCTURE_OR_ROLLBACK_HOLD")
    def test_13_wrong_history_head(self):
        self.check(initial=dataclasses.replace(self.good,receipt_head=h("fork")),expected="RECEIPT_HEAD_FORK_HOLD")
    def test_14_changed_signed_decision(self):
        self.check(initial=dataclasses.replace(self.good,decision="DENY"),expected="RECEIPT_HEAD_FORK_HOLD")
    def test_15_readback_disappears(self):
        def fail(_):raise OSError("missing")
        self.check(readback=fail,expected="EXTERNAL_READBACK_UNAVAILABLE_HOLD")
    def test_16_admission_failure_is_uncertain(self):
        def fail(_):raise OSError("timeout")
        self.check(admit=fail,expected="ADMISSION_TRANSPORT_UNCERTAIN_HOLD")
    def test_17_conflicting_signed_decision(self):
        self.check(later=self.make(decision="DENY"),expected="ADMISSION_READBACK_EQUIVOCATION_HOLD")
    def test_18_conflicting_signed_history(self):
        self.check(later=self.make(sequence=2,predecessor=self.good.receipt_head),expected="ADMISSION_READBACK_EQUIVOCATION_HOLD")
    def test_19_readback_forgery(self):
        self.check(later=dataclasses.replace(self.good,signature=b"invalid"),expected="INVALID_RECEIPT_SIGNATURE_HOLD")
    def test_20_untrusted_public_key(self):
        key=Ed25519PrivateKey.generate()
        swapped=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.check(pin=dataclasses.replace(self.pin,public_key=swapped),expected="INVALID_RECEIPT_SIGNATURE_HOLD")
    def test_21_same_source_domain(self):
        self.check(pin=dataclasses.replace(self.pin,domain="github.com"),expected="UNTRUSTED_CUSTODIAN_PIN_HOLD")
    def test_22_absent_receipt(self):
        self.check(admit=lambda _:None,expected="RECEIPT_MISSING_OR_MALFORMED_HOLD")
    def test_23_invalid_challenge(self):
        self.check(ch=dataclasses.replace(self.ch,nonce_digest="bad"),expected="INVALID_CHALLENGE_HOLD")
    def test_24_deterministic(self):
        a=self.check();b=self.check()
        self.assertEqual(a,b)

if __name__=="__main__":unittest.main()
