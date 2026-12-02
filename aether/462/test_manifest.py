import copy,unittest
import manifest as q
class Test462(unittest.TestCase):
 def setUp(self):
    self.s={**q.HOLD,"classification":q.SOURCE,"historical_445_amended":False,"independent_external_custodian_observed":False,"source444":"SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD","source445":"SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD",**q.PINS}
 def test_empty(self):self.assertTrue(q.verify(q.qualify(self.s)))
 def test_determinism(self):self.assertEqual(q.canonical(q.qualify(self.s)),q.canonical(q.qualify(copy.deepcopy(self.s))))
 def test_immutable_source(self):
    old=copy.deepcopy(self.s);q.qualify(self.s);self.assertEqual(old,self.s)
 def test_missing(self):self.assertEqual(q.qualify(None)["classification"],"AETHER461_RECEIPT_UNQUALIFIED_HOLD")
 def test_governance(self):
    self.s["physical_act_allowed"]=True;self.assertEqual(q.qualify(self.s)["classification"],"AETHER461_GOVERNANCE_FORK_HOLD")
 def test_digest(self):
    self.s["original_445_zip_sha256"]="f"*64;self.assertEqual(q.qualify(self.s)["classification"],"HISTORICAL_DIGEST_FORK_HOLD")
 def test_history(self):
    self.s["historical_445_amended"]=True;self.assertEqual(q.qualify(self.s)["classification"],"HISTORICAL_REPRODUCTION_FORK_HOLD")
 def test_proposal_rejected(self):
    r=q.qualify(self.s,{"fake":"witness"});self.assertEqual(r["classification"],"UNANCHORED_WITNESS_PROPOSAL_REJECTED_HOLD");self.assertEqual(r["witness_count"],0)
 def test_registry_fork(self):
    r=q.qualify(self.s);r["witness_registry"]["entries"].append({});self.assertFalse(q.verify(r))
 def test_manifest_fork(self):
    r=q.qualify(self.s);r["source_manifest"]["historical_445_missing_444_id"]=False;self.assertFalse(q.verify(r))
 def test_hashes(self):
    r=q.qualify(self.s);self.assertEqual(len(r["source_manifest_sha256"]),64);self.assertEqual(len(r["witness_registry_sha256"]),64)
 def test_hold(self):
    r=q.qualify(self.s);self.assertFalse(r["independent_custody_verified"]);self.assertEqual(r["operational_authority"],"HOLD")
if __name__=="__main__":unittest.main()
