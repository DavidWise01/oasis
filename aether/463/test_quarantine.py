import unittest,copy
import quarantine as q
class Test463(unittest.TestCase):
 def setUp(self):
    self.s={**q.m.HOLD,"classification":q.m.SOURCE,"historical_445_amended":False,"independent_external_custodian_observed":False,"source444":"SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD","source445":"SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD",**q.m.PINS}
    self.parent=q.m.qualify(self.s)
    self.proposal={"claimed_domain":"independent.example","claimed_custodian_id":"test-only","evidence_sha256":"a"*64,"key_sha256":"b"*64,"anchor_url":"https://independent.example/key","challenge_sha256":"c"*64}
 def test_empty(self):self.assertTrue(q.verify(self.parent,q.record(self.parent)))
 def test_proposal_quarantined(self):
    r=q.record(self.parent,self.proposal)
    self.assertTrue(q.verify(self.parent,r));self.assertEqual(len(r["quarantine"]["quarantined_proposals"]),1)
 def test_no_admission(self):
    r=q.record(self.parent,self.proposal);self.assertEqual(r["quarantine"]["accepted_witness_count"],0);self.assertFalse(r["independent_custody_verified"])
 def test_parent_unchanged(self):
    old=copy.deepcopy(self.parent);q.record(self.parent,self.proposal);self.assertEqual(self.parent,old)
 def test_source_missing(self):self.assertEqual(q.record({})["classification"],"AETHER462_MANIFEST_OR_REGISTRY_INVALID_HOLD")
 def test_proposal_missing_field(self):
    del self.proposal["key_sha256"];self.assertEqual(q.record(self.parent,self.proposal)["classification"],"PROPOSAL_SCHEMA_INVALID_HOLD")
 def test_digest_invalid(self):
    self.proposal["evidence_sha256"]="invalid";self.assertEqual(q.record(self.parent,self.proposal)["classification"],"PROPOSAL_HASH_FORMAT_INVALID_HOLD")
 def test_deterministic(self):self.assertEqual(q.canon(q.record(self.parent,self.proposal)),q.canon(q.record(self.parent,self.proposal)))
 def test_tampered_entry(self):
    r=q.record(self.parent,self.proposal);r["quarantine"]["quarantined_proposals"][0]["decision"]="ADMITTED";self.assertFalse(q.verify(self.parent,r))
 def test_tampered_head(self):
    r=q.record(self.parent,self.proposal);r["quarantine"]["quarantine_head_sha256"]="0"*64;self.assertFalse(q.verify(self.parent,r))
 def test_tampered_registry(self):
    r=q.record(self.parent);r["witness_registry_sha256"]="0"*64;self.assertFalse(q.verify(self.parent,r))
 def test_tampered_source(self):
    r=q.record(self.parent);self.parent["source_manifest"]["original_444"]["zip_sha256"]="0"*64;self.assertFalse(q.verify(self.parent,r))
if __name__=="__main__":unittest.main()
