import dataclasses
import hashlib
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from readback import Original, Readback, TrustPin, canonical, verify, MAX_ZIP_BYTES

DATA = b"synthetic archive fixture; no externally acquired original bytes"
DIGEST = hashlib.sha256(DATA).hexdigest()
HEAD = hashlib.sha256(b"synthetic anchored receipt head").hexdigest()
ORIGINAL = Original(15633242795, DIGEST)

class DualReadbackTests(unittest.TestCase):
    def setUp(self):
        self.keys = [Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()]
        self.pins = []
        self.records = []
        for n,domain in enumerate(("keeper-one.example", "keeper-two.example")):
            custodian=f"keeper-{n+1}"
            key_id=f"key-{n+1}"
            key=self.keys[n]
            pin=TrustPin(custodian,domain,key_id,key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
            unsigned=Readback(custodian,domain,f"https://{domain}/archive",key_id,
                ORIGINAL.artifact_id,DIGEST,HEAD,"2026-12-02T21:00:00Z",DATA,b"")
            record=dataclasses.replace(unsigned,signature=key.sign(canonical(unsigned.payload())))
            self.pins.append(pin)
            self.records.append(record)
    def verdict(self,first=None,second=None,pin1=None,pin2=None,head=HEAD):
        r=verify(ORIGINAL,self.records[0] if first is None else first,
                 self.records[1] if second is None else second,
                 self.pins[0] if pin1 is None else pin1,
                 self.pins[1] if pin2 is None else pin2,head)
        self.assertEqual(r["authority"],"HOLD")
        self.assertEqual(r["accepted_witnesses"],0)
        for k in ("independently_anchored","independent_custody_verified",
                  "real_external_acquisition_performed","trusted_timestamp_verified",
                  "recovery_authorized","historical_repair_authorized"):
            self.assertFalse(r[k])
        return r["classification"]
    def change(self,n=0,**kw):
        return dataclasses.replace(self.records[n],**kw)
    def test_dual_signed_stays_hold(self):
        self.assertEqual(self.verdict(),"DUAL_SIGNED_READBACK_CUSTODY_UNPROVEN_HOLD")
    def test_no_first_readback(self):
        self.assertEqual(verify(ORIGINAL,None,self.records[1],*self.pins,HEAD)["classification"],"MISSING_READBACK_HOLD")
    def test_no_second_readback(self):
        self.assertEqual(verify(ORIGINAL,self.records[0],None,*self.pins,HEAD)["classification"],"MISSING_READBACK_HOLD")
    def test_wrong_artifact(self):
        self.assertEqual(self.verdict(first=self.change(artifact_id=1)),"ORIGINAL_COMMITMENT_FORK_HOLD")
    def test_wrong_claimed_sha(self):
        self.assertEqual(self.verdict(first=self.change(original_sha256="0"*64)),"ORIGINAL_COMMITMENT_FORK_HOLD")
    def test_corrupt_original_bytes(self):
        self.assertEqual(self.verdict(second=self.change(1,zip_bytes=b"counterfeit")),"ORIGINAL_BYTES_FORK_HOLD")
    def test_oversized_zip(self):
        self.assertEqual(self.verdict(first=self.change(zip_bytes=b"x"*(MAX_ZIP_BYTES+1))),"ORIGINAL_BYTES_FORK_HOLD")
    def test_invalid_receipt_head(self):
        self.assertEqual(self.verdict(first=self.change(receipt_head_sha256="bad")),"INVALID_RECEIPT_HEAD_HOLD")
    def test_different_head(self):
        self.assertEqual(self.verdict(second=self.change(1,receipt_head_sha256="1"*64)),"INDEPENDENT_HEAD_FORK_OR_ABSENT_HOLD")
    def test_absent_head(self):
        self.assertEqual(self.verdict(head=""),"INDEPENDENT_HEAD_FORK_OR_ABSENT_HOLD")
    def test_same_domain(self):
        self.assertEqual(self.verdict(second=self.change(1,domain=self.records[0].domain)),"ENDPOINT_DOMAIN_MISMATCH_HOLD")
    def test_same_custodian(self):
        self.assertEqual(self.verdict(second=self.change(1,custodian=self.records[0].custodian)),"CUSTODY_DOMAIN_NOT_SEPARATE_HOLD")
    def test_first_github_domain(self):
        self.assertEqual(self.verdict(first=self.change(domain="github.com",endpoint="https://github.com/archive")),"CUSTODY_DOMAIN_NOT_SEPARATE_HOLD")
    def test_http_endpoint(self):
        self.assertEqual(self.verdict(first=self.change(endpoint="http://keeper-one.example/archive")),"ENDPOINT_DOMAIN_MISMATCH_HOLD")
    def test_endpoint_host_substitution(self):
        self.assertEqual(self.verdict(first=self.change(endpoint="https://evil.example/archive")),"ENDPOINT_DOMAIN_MISMATCH_HOLD")
    def test_endpoint_userinfo(self):
        self.assertEqual(self.verdict(first=self.change(endpoint="https://name@keeper-one.example/archive")),"ENDPOINT_DOMAIN_MISMATCH_HOLD")
    def test_signature_tamper(self):
        self.assertEqual(self.verdict(first=self.change(signature=b"invalid")),"READBACK_SIGNATURE_INVALID_HOLD")
    def test_timestamp_tamper(self):
        self.assertEqual(self.verdict(first=self.change(observed_at="2026-12-03T21:00:00Z")),"READBACK_SIGNATURE_INVALID_HOLD")
    def test_unpinned_key(self):
        self.assertEqual(self.verdict(pin1=False),"UNPINNED_CUSTODIAN_HOLD")
    def test_swapped_custodian_pins(self):
        self.assertEqual(self.verdict(pin1=self.pins[1]),"UNPINNED_CUSTODIAN_HOLD")
    def test_wrong_public_key(self):
        self.assertEqual(self.verdict(pin1=dataclasses.replace(self.pins[0],public_key=self.pins[1].public_key)),"READBACK_SIGNATURE_INVALID_HOLD")
    def test_invalid_timestamp(self):
        self.assertEqual(self.verdict(first=self.change(observed_at="not-time")),"INVALID_READBACK_METADATA_HOLD")
    def test_invalid_original_commitment(self):
        with self.assertRaises(ValueError):
            verify(Original(0,DIGEST),*self.records,*self.pins,HEAD)
    def test_deterministic_results(self):
        self.assertEqual(self.verdict(),self.verdict())

if __name__ == "__main__":
    unittest.main()
