import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from acquisition import Original, ExternalRecord, TrustAnchor, canonical, verify

BYTES = b"original hosted ZIP fixture; not an actual GitHub artifact"
DIGEST = hashlib.sha256(BYTES).hexdigest()
ORIGINAL = Original(15633242795, DIGEST)

class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        key=Ed25519PrivateKey.generate()
        self.key=key
        self.trust=TrustAnchor("custodian-a","other.example","key-1",key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
        unsigned=ExternalRecord("custodian-a","other.example","external-1","2026-12-02T12:00:00Z",ORIGINAL.artifact_id,DIGEST,DIGEST,"key-1",b"")
        self.rec=dataclasses.replace(unsigned,signature=key.sign(canonical(unsigned.claims())))
    def classify(self, rec=None, data=BYTES, trust=None, original=ORIGINAL):
        result=verify(original,self.rec if rec is None else rec,data,self.trust if trust is None else trust)
        self.assertEqual(result["authority"],"HOLD")
        self.assertEqual(result["accepted_witnesses"],0)
        for k in ("real_acquisition_performed","source_authentication_independently_verified","independent_retention_verified","trusted_timestamp_verified","independent_custody_verified","recovery_authorized","original_reissued"):
            self.assertFalse(result[k])
        return result["classification"]
    def changed(self, **kw):
        return dataclasses.replace(self.rec,**kw)

    def test_signed_parity_not_independence(self):
        self.assertEqual(self.classify(),"SIGNED_EXTERNAL_BYTES_PARITY_CUSTODY_UNPROVEN_HOLD")
    def test_missing_record(self):
        self.assertEqual(verify(ORIGINAL,None,BYTES,self.trust)["classification"],"EXTERNAL_SOURCE_UNAVAILABLE_HOLD")
    def test_missing_bytes(self):
        self.assertEqual(self.classify(data=None),"EXTERNAL_SOURCE_UNAVAILABLE_HOLD")
    def test_missing_pin(self):
        self.assertEqual(self.classify(trust=False),"UNPINNED_EXTERNAL_CUSTODIAN_HOLD")
    def test_corrupted_retained_zip(self):
        self.assertEqual(self.classify(data=b"tampered"),"EXTERNAL_RETAINED_BYTES_FORK_HOLD")
    def test_changed_retained_digest(self):
        self.assertEqual(self.classify(self.changed(retained_zip_sha256="0"*64)),"EXTERNAL_RETAINED_BYTES_FORK_HOLD")
    def test_wrong_original_id(self):
        self.assertEqual(self.classify(self.changed(original_artifact_id=55)),"EXTERNAL_ORIGINAL_FORK_HOLD")
    def test_wrong_original_hash(self):
        self.assertEqual(self.classify(self.changed(original_zip_sha256="0"*64)),"EXTERNAL_ORIGINAL_FORK_HOLD")
    def test_same_provider(self):
        self.assertEqual(self.classify(self.changed(custody_domain="github.com")),"SAME_PROVIDER_CUSTODY_HOLD")
    def test_unpinned_custodian(self):
        self.assertEqual(self.classify(self.changed(custodian_id="unknown")),"UNPINNED_EXTERNAL_CUSTODIAN_HOLD")
    def test_unpinned_domain(self):
        self.assertEqual(self.classify(self.changed(custody_domain="new.example")),"UNPINNED_EXTERNAL_CUSTODIAN_HOLD")
    def test_unpinned_key_id(self):
        self.assertEqual(self.classify(self.changed(key_id="newkey")),"UNPINNED_EXTERNAL_CUSTODIAN_HOLD")
    def test_invalid_signature(self):
        self.assertEqual(self.classify(self.changed(signature=b"fake")),"EXTERNAL_SIGNATURE_INVALID_HOLD")
    def test_changed_timestamp_invalidates_signature(self):
        self.assertEqual(self.classify(self.changed(timestamp="2026-12-03T00:00:00Z")),"EXTERNAL_SIGNATURE_INVALID_HOLD")
    def test_changed_record_id_invalidates_signature(self):
        self.assertEqual(self.classify(self.changed(record_id="external-2")),"EXTERNAL_SIGNATURE_INVALID_HOLD")
    def test_missing_timestamp_suffix(self):
        self.assertEqual(self.classify(self.changed(timestamp="2026-12-02")),"EXTERNAL_RECORD_INVALID_HOLD")
    def test_invalid_retained_hash(self):
        self.assertEqual(self.classify(self.changed(retained_zip_sha256="bad")),"EXTERNAL_RECORD_INVALID_HOLD")
    def test_substituted_public_key(self):
        other=Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.assertEqual(self.classify(trust=dataclasses.replace(self.trust,ed25519_public_key=other)),"EXTERNAL_SIGNATURE_INVALID_HOLD")
    def test_invalid_public_key(self):
        self.assertEqual(self.classify(trust=dataclasses.replace(self.trust,ed25519_public_key=b"bad")),"UNPINNED_EXTERNAL_CUSTODIAN_HOLD")
    def test_invalid_original_commitment(self):
        with self.assertRaises(ValueError):
            verify(Original(-1,DIGEST),self.rec,BYTES,self.trust)
    def test_repeatability(self):
        self.assertEqual(self.classify(),self.classify())

if __name__=="__main__":
    unittest.main()
