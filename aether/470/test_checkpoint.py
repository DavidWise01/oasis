import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from checkpoint import Checkpoint, TrustPin, canonical, verify

ARTIFACT = 15633242795
DIGEST = hashlib.sha256(b"immutable original fixture").hexdigest()

class Qualification(unittest.TestCase):
    def setUp(self):
        self.private = Ed25519PrivateKey.generate()
        self.pin = TrustPin("external-key-1", self.private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw), "custodian-a", "external.example")
        raw = Checkpoint(ARTIFACT, DIGEST, "2026-12-02T00:00:00Z", "custodian-a", "external.example", "external-key-1", b"")
        self.cp = dataclasses.replace(raw, signature=self.private.sign(canonical(raw.claims())))

    def verdict(self, cp=None, pin=None, original=ARTIFACT, digest=DIGEST):
        r = verify(checkpoint=cp or self.cp, trust_pin=self.pin if pin is None else pin, original_artifact_id=original, original_zip_sha256=digest)
        self.assertEqual(r["authority"], "HOLD")
        self.assertEqual(r["accepted_witnesses"], 0)
        self.assertFalse(r["recovery_authorized"])
        self.assertFalse(r["separate_custody_verified"])
        self.assertFalse(r["timestamp_independently_verified"])
        self.assertFalse(r["original_reissued"])
        return r["classification"]

    def altered(self, **kw):
        return dataclasses.replace(self.cp, **kw)

    def test_valid_signed_claim_still_hold(self):
        self.assertEqual(self.verdict(), "SIGNATURE_VERIFIED_CUSTODY_UNPROVEN_HOLD")
    def test_forged_signature(self):
        self.assertEqual(self.verdict(self.altered(signature=b"0"*64)), "SIGNATURE_INVALID_HOLD")
    def test_wrong_artifact(self):
        self.assertEqual(self.verdict(self.altered(artifact_id=42)), "ORIGINAL_PARITY_FORK_HOLD")
    def test_wrong_zip_digest(self):
        self.assertEqual(self.verdict(self.altered(zip_sha256="0"*64)), "ORIGINAL_PARITY_FORK_HOLD")
    def test_changed_timestamp(self):
        self.assertEqual(self.verdict(self.altered(observed_at="2026-12-03T00:00:00Z")), "SIGNATURE_INVALID_HOLD")
    def test_changed_custodian(self):
        self.assertEqual(self.verdict(self.altered(custodian_id="custodian-b")), "CUSTODIAN_PIN_MISMATCH_HOLD")
    def test_changed_domain(self):
        self.assertEqual(self.verdict(self.altered(custody_domain="other.example")), "CUSTODIAN_PIN_MISMATCH_HOLD")
    def test_same_provider(self):
        self.assertEqual(self.verdict(self.altered(custody_domain="github.com")), "SAME_PROVIDER_DOMAIN_HOLD")
    def test_changed_key_id(self):
        self.assertEqual(self.verdict(self.altered(key_id="substituted")), "CUSTODIAN_PIN_MISMATCH_HOLD")
    def test_missing_pin(self):
        self.assertEqual(self.verdict(pin=False), "CUSTODIAN_PIN_MISMATCH_HOLD")
    def test_replaced_key(self):
        other=Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.assertEqual(self.verdict(pin=dataclasses.replace(self.pin,public_key=other)), "SIGNATURE_INVALID_HOLD")
    def test_malformed_public_key(self):
        self.assertEqual(self.verdict(pin=dataclasses.replace(self.pin,public_key=b"tiny")), "CUSTODIAN_PIN_MISMATCH_HOLD")
    def test_malformed_time(self):
        self.assertEqual(self.verdict(self.altered(observed_at="tomorrow")), "INVALID_CHECKPOINT_HOLD")
    def test_malformed_hash(self):
        self.assertEqual(self.verdict(self.altered(zip_sha256="xyz")), "INVALID_CHECKPOINT_HOLD")
    def test_missing_signature(self):
        self.assertEqual(self.verdict(self.altered(signature=b"")), "SIGNATURE_INVALID_HOLD")
    def test_original_commitment_rewrite(self):
        self.assertEqual(self.verdict(digest="1"*64), "ORIGINAL_PARITY_FORK_HOLD")
    def test_invalid_original_ref(self):
        with self.assertRaises(ValueError):
            self.verdict(original=-1)
    def test_deterministic_digest(self):
        a=verify(checkpoint=self.cp,trust_pin=self.pin,original_artifact_id=ARTIFACT,original_zip_sha256=DIGEST)
        b=verify(checkpoint=self.cp,trust_pin=self.pin,original_artifact_id=ARTIFACT,original_zip_sha256=DIGEST)
        self.assertEqual(a,b)

if __name__ == "__main__":
    unittest.main()
