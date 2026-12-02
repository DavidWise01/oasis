import dataclasses, hashlib, unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from remote import AnchorPin, Readback, canonical, assess, compare_two

def h(x): return hashlib.sha256(x.encode()).hexdigest()
ZIP,HEAD,ENROLL=h("original"),h("frozen"),h("pin")
NONCE="7dc3d98885a09fcba19c9d30566b4b0c"

class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.k=Ed25519PrivateKey.generate()
        self.pin=AnchorPin("custodian-a","keeper-a.example","key-a",
            self.k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),ENROLL)
        self.r=self.sign(Readback("custodian-a","keeper-a.example","key-a",
            "https://keeper-a.example/readback",ENROLL,15633242795,ZIP,HEAD,5,NONCE,10,b""))
    def sign(self,r): return dataclasses.replace(r,signature=self.k.sign(canonical(r.payload())))
    def change(self,**kw): return dataclasses.replace(self.r,**kw)
    def check(self,r=None,pin=None,expected=None,**kw):
        args=dict(artifact_id=15633242795,original_zip_sha256=ZIP,expected_head=HEAD,
                  min_event_count=5,nonce=NONCE,min_epoch=10)
        args.update(kw)
        out=assess(self.pin if pin is None else pin,self.r if r is None else r,**args)
        self.assertEqual(out["authority"],"HOLD")
        self.assertEqual(out["accepted_witnesses"],0)
        for name in ("actual_network_acquisition","external_storage_verified",
                     "independent_custody_verified","recovery_authorized",
                     "historical_repair_authorized"):
            self.assertFalse(out[name])
        if expected: self.assertEqual(out["classification"],expected)
        return out
    def test_01_valid_claim_still_hold(self):
        self.check(expected="KEY_PINNED_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD")
    def test_02_missing_pin(self):
        self.check(pin=False,expected="MISSING_REMOTE_EVIDENCE_HOLD")
    def test_03_wrong_enrollment(self):
        self.check(r=self.change(enrollment_commitment=h("evil")),expected="TRUST_PIN_OR_ENROLLMENT_FORK_HOLD")
    def test_04_unpinned_custodian(self):
        self.check(r=self.change(custodian_id="other"),expected="TRUST_PIN_OR_ENROLLMENT_FORK_HOLD")
    def test_05_wrong_original(self):
        self.check(r=self.change(original_zip_sha256=h("other")),expected="ORIGINAL_COMMITMENT_FORK_HOLD")
    def test_06_invalid_signature(self):
        self.check(r=self.change(signature=b"bad"),expected="REMOTE_SIGNATURE_INVALID_HOLD")
    def test_07_unsigned_epoch_tamper(self):
        self.check(r=self.change(readback_epoch=9),expected="REMOTE_SIGNATURE_INVALID_HOLD")
    def test_08_signed_old_epoch(self):
        self.check(r=self.sign(self.change(readback_epoch=9)),expected="REMOTE_ROLLBACK_HOLD")
    def test_09_signed_event_rollback(self):
        self.check(r=self.sign(self.change(frozen_event_count=4)),expected="REMOTE_ROLLBACK_HOLD")
    def test_10_unsigned_head_tamper(self):
        self.check(r=self.change(frozen_head_sha256=h("fork")),expected="REMOTE_SIGNATURE_INVALID_HOLD")
    def test_11_signed_conflicting_head(self):
        self.check(r=self.sign(self.change(frozen_head_sha256=h("fork"))),expected="REMOTE_HEAD_SUBSTITUTION_OR_SPLIT_HOLD")
    def test_12_replayed_nonce(self):
        self.check(r=self.sign(self.change(challenge_nonce="oldnonce-0123456789")),expected="REMOTE_REPLAYED_NONCE_HOLD")
    def test_13_endpoint_wrong_domain(self):
        self.check(r=self.change(endpoint="https://evil.example/"),expected="ENDPOINT_PROVENANCE_CLAIM_INVALID_HOLD")
    def test_14_http_downgrade(self):
        self.check(r=self.change(endpoint="http://keeper-a.example/"),expected="ENDPOINT_PROVENANCE_CLAIM_INVALID_HOLD")
    def test_15_endpoint_userinfo(self):
        self.check(r=self.change(endpoint="https://bad@keeper-a.example/"),expected="ENDPOINT_PROVENANCE_CLAIM_INVALID_HOLD")
    def test_16_same_provider(self):
        self.check(r=self.change(custody_domain="github.com",endpoint="https://github.com/readback"),expected="SAME_PROVIDER_CUSTODY_HOLD")
    def test_17_key_substitution(self):
        other=Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.check(pin=dataclasses.replace(self.pin,public_key=other),expected="REMOTE_SIGNATURE_INVALID_HOLD")
    def test_18_malformed_pin(self):
        self.check(pin=dataclasses.replace(self.pin,public_key=b"bad"),expected="MALFORMED_REMOTE_EVIDENCE_HOLD")
    def test_19_invalid_original(self):
        with self.assertRaises(ValueError): self.check(artifact_id=0)
    def test_20_wrong_expected_head(self):
        self.check(expected_head=h("different"),expected="REMOTE_HEAD_SUBSTITUTION_OR_SPLIT_HOLD")
    def test_21_wrong_challenge_nonce(self):
        self.check(nonce="a"*32,expected="REMOTE_REPLAYED_NONCE_HOLD")
    def test_22_two_claims_match_no_authority(self):
        second=self.change(custodian_id="custodian-b",custody_domain="keeper-b.example")
        self.assertEqual(compare_two(self.r,second)["classification"],"DUAL_DOMAIN_CLAIMS_MATCH_CUSTODY_UNPROVEN_HOLD")
    def test_23_split_history(self):
        second=self.change(custodian_id="custodian-b",custody_domain="keeper-b.example",frozen_head_sha256=h("fork"))
        self.assertEqual(compare_two(self.r,second)["classification"],"DUAL_DOMAIN_SPLIT_HISTORY_HOLD")
    def test_24_same_claimed_custodian(self):
        self.assertEqual(compare_two(self.r,self.r)["classification"],"SAME_ASSERTED_CUSTODIAN_HOLD")
    def test_25_missing_second(self):
        self.assertEqual(compare_two(self.r,None)["classification"],"MISSING_PAIR_HOLD")

if __name__=="__main__": unittest.main()
