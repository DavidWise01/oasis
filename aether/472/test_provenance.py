import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from provenance import Pin, Receipt, canonical, verify_chain, ZERO

ARTIFACT = 15633242795
ZIP = hashlib.sha256(b"synthetic archive fixture").hexdigest()
TLS = hashlib.sha256(b"synthetic tls peer metadata").hexdigest()

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.key=Ed25519PrivateKey.generate()
        self.pin=Pin("key-a",self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"external.example")
        self.receipts=[self.make(1,ZERO)]
    def make(self,n,prior):
        unsigned=Receipt(n,prior,ARTIFACT,ZIP,ZIP,"https://external.example/receipts/1",
                         "external.example",TLS,"2026-12-02T20:00:00Z","key-a",b"")
        return dataclasses.replace(unsigned,signature=self.key.sign(canonical(unsigned.payload())))
    def verdict(self,receipts=None,pin=None,anchor=None,max_receipts=1024):
        result=verify_chain(self.receipts if receipts is None else receipts,
            original_artifact_id=ARTIFACT,original_zip_sha256=ZIP,
            pin=self.pin if pin is None else pin,externally_anchored_head=anchor,max_receipts=max_receipts)
        self.assertEqual(result["authority"],"HOLD")
        self.assertEqual(result["accepted_witnesses"],0)
        for flag in ("verified_live_external_acquisition","independently_authenticated_channel",
                     "trusted_time_verified","independent_retention_verified",
                     "independent_custody_verified","recovery_authorized","historical_repair_authorized"):
            self.assertFalse(result[flag])
        return result["classification"]
    def altered(self,**kwargs):
        return dataclasses.replace(self.receipts[0],**kwargs)
    def test_single_signed_receipt_no_anchor(self):
        self.assertEqual(self.verdict(),"SIGNED_RECEIPT_CHAIN_UNANCHORED_HOLD")
    def test_asserted_matching_anchor_not_independent(self):
        self.assertEqual(self.verdict(anchor=self.receipts[0].receipt_sha256()),"ASSERTED_HEAD_MATCH_CUSTODY_UNPROVEN_HOLD")
    def test_absent_receipts(self):
        self.assertEqual(self.verdict(receipts=[]),"NO_EXTERNAL_RECEIPTS_HOLD")
    def test_capacity_exhaustion(self):
        self.assertEqual(self.verdict(max_receipts=0),"RECEIPT_CAPACITY_OR_TYPE_HOLD")
    def test_malformed_receipt(self):
        self.assertEqual(self.verdict(receipts=["not receipt"]),"RECEIPT_MALFORMED_HOLD")
    def test_duplicate_sequence(self):
        self.assertEqual(self.verdict(receipts=[self.receipts[0],self.receipts[0]]),"RECEIPT_REPLAY_OR_ANCESTRY_FORK_HOLD")
    def test_gap_in_sequence(self):
        self.assertEqual(self.verdict(receipts=[self.make(2,ZERO)]),"RECEIPT_REPLAY_OR_ANCESTRY_FORK_HOLD")
    def test_wrong_predecessor(self):
        self.assertEqual(self.verdict(receipts=[self.make(1,"a"*64)]),"RECEIPT_REPLAY_OR_ANCESTRY_FORK_HOLD")
    def test_two_valid_receipts(self):
        two=self.make(2,self.receipts[0].receipt_sha256())
        self.assertEqual(self.verdict(receipts=[self.receipts[0],two],anchor=two.receipt_sha256()),"ASSERTED_HEAD_MATCH_CUSTODY_UNPROVEN_HOLD")
    def test_wrong_artifact(self):
        self.assertEqual(self.verdict(receipts=[self.altered(artifact_id=1)]),"ORIGINAL_BYTE_PARITY_FORK_HOLD")
    def test_wrong_zip(self):
        self.assertEqual(self.verdict(receipts=[self.altered(acquired_zip_sha256="1"*64)]),"ORIGINAL_BYTE_PARITY_FORK_HOLD")
    def test_missing_tls_hash(self):
        self.assertEqual(self.verdict(receipts=[self.altered(asserted_tls_peer_sha256="bad")]),"PROVENANCE_METADATA_INVALID_HOLD")
    def test_non_tls_endpoint(self):
        self.assertEqual(self.verdict(receipts=[self.altered(endpoint="http://example.test")]),"PROVENANCE_METADATA_INVALID_HOLD")
    def test_same_provider(self):
        self.assertEqual(self.verdict(receipts=[self.altered(asserted_domain="github.com")]),"SAME_PROVIDER_CLAIM_HOLD")
    def test_wrong_signer_pin(self):
        self.assertEqual(self.verdict(pin=False),"UNPINNED_ACQUISITION_SIGNER_HOLD")
    def test_signature_forgery(self):
        self.assertEqual(self.verdict(receipts=[self.altered(signature=b"0"*64)]),"ACQUISITION_SIGNATURE_INVALID_HOLD")
    def test_timestamp_tamper(self):
        self.assertEqual(self.verdict(receipts=[self.altered(timestamp="2026-12-03T20:00:00Z")]),"ACQUISITION_SIGNATURE_INVALID_HOLD")
    def test_wrong_head(self):
        self.assertEqual(self.verdict(anchor="f"*64),"EXTERNAL_HEAD_FORK_HOLD")
    def test_malformed_head(self):
        self.assertEqual(self.verdict(anchor="oops"),"EXTERNAL_HEAD_FORK_HOLD")
    def test_deterministic_digest(self):
        self.assertEqual(self.receipts[0].receipt_sha256(),self.receipts[0].receipt_sha256())
    def test_invalid_original(self):
        with self.assertRaises(ValueError):
            verify_chain(self.receipts,original_artifact_id=-1,original_zip_sha256=ZIP,pin=self.pin)
    def test_changed_endpoint_invalidates_signature(self):
        self.assertEqual(self.verdict(receipts=[self.altered(endpoint="https://external.example/substitute")]),"ACQUISITION_SIGNATURE_INVALID_HOLD")

if __name__=="__main__":
    unittest.main()
