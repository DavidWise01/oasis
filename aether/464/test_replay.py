import unittest,copy
import replay as r
class Test464(unittest.TestCase):
 def setUp(self):
    self.baseline={**r.HOLD,"classification":"WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD","source_manifest_sha256":r.BASE_MANIFEST,"witness_registry_sha256":r.BASE_REGISTRY}
    data={"schema":"aether-463/quarantine/v1","source_manifest_sha256":r.BASE_MANIFEST,"accepted_registry_sha256":r.BASE_REGISTRY,"genesis_sha256":r.BASE_HEAD,"quarantined_proposals":[],"quarantine_head_sha256":r.BASE_HEAD,"accepted_witness_count":0,"witness_registry_unchanged":True}
    self.baseline["quarantine"]=data
    self.baseline["quarantine_sha256"]=r.q.sha(r.q.canon(data))
 def candidate(self,names):
    c=copy.deepcopy(self.baseline);entries=[];prev=r.BASE_HEAD
    for i,name in enumerate(names,1):
        item={"sequence":i,"proposal_sha256":r.q.sha(name.encode()),"decision":"QUARANTINED_UNVERIFIED_HOLD","previous_sha256":prev}
        item["receipt_sha256"]=r.q.sha(r.q.canon(item));entries.append(item);prev=item["receipt_sha256"]
    c["quarantine"]["quarantined_proposals"]=entries
    c["quarantine"]["quarantine_head_sha256"]=prev
    c["quarantine_sha256"]=r.q.sha(r.q.canon(c["quarantine"]))
    return c
 def test_empty_replay(self):
    self.assertTrue(r.validate_base(self.baseline))
    self.assertEqual(r.evaluate(self.baseline)["classification"],"QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD")
 def test_duplicate_head(self):
    a=self.candidate(["a"]);v=r.evaluate(self.baseline,[a,copy.deepcopy(a)])
    self.assertEqual(v["classification"],"QUARANTINE_PREFIX_EXTENSION_OBSERVED_UNCOMMITTED_HOLD")
    self.assertEqual(len(v["candidate_heads"]),1)
 def test_competing_heads(self):
    v=r.evaluate(self.baseline,[self.candidate(["a"]),self.candidate(["b"])])
    self.assertEqual(v["classification"],"COMPETING_QUARANTINE_BRANCHES_DETECTED_HOLD")
 def test_extensions_not_forks(self):
    v=r.evaluate(self.baseline,[self.candidate(["a"]),self.candidate(["a","b"])])
    self.assertEqual(v["classification"],"QUARANTINE_PREFIX_EXTENSION_OBSERVED_UNCOMMITTED_HOLD")
 def test_deep_competing_heads(self):
    v=r.evaluate(self.baseline,[self.candidate(["a","b"]),self.candidate(["a","c"])])
    self.assertEqual(v["classification"],"COMPETING_QUARANTINE_BRANCHES_DETECTED_HOLD")
 def test_reject_tamper(self):
    a=self.candidate(["a"]);a["quarantine"]["quarantined_proposals"][0]["receipt_sha256"]="0"*64
    self.assertEqual(r.evaluate(self.baseline,[a])["classification"],"CANDIDATE_HASH_CHAIN_OR_GOVERNANCE_INVALID_HOLD")
 def test_reject_registry_fork(self):
    a=self.candidate(["a"]);a["witness_registry_sha256"]="0"*64
    self.assertEqual(r.evaluate(self.baseline,[a])["classification"],"CANDIDATE_HASH_CHAIN_OR_GOVERNANCE_INVALID_HOLD")
 def test_baseline_fork(self):
    self.baseline["quarantine"]["quarantine_head_sha256"]="0"*64
    self.assertEqual(r.evaluate(self.baseline)["classification"],"PINNED_463_BASELINE_INVALID_HOLD")
 def test_no_admission(self):
    v=r.evaluate(self.baseline,[self.candidate(["a"]),self.candidate(["b"])])
    self.assertEqual(v["accepted_witness_count"],0);self.assertFalse(v["independent_custody_verified"])
 def test_no_atomic_claim(self):
    v=r.evaluate(self.baseline,[self.candidate(["a"])])
    self.assertFalse(v["independently_atomic_storage_verified"])
 def test_no_mutation(self):
    before=copy.deepcopy(self.baseline);r.evaluate(self.baseline,[self.candidate(["a"])])
    self.assertEqual(self.baseline,before)
 def test_capacity(self):
    self.assertEqual(r.evaluate(self.baseline,[self.candidate([])]*33)["classification"],"CANDIDATE_SET_BOUND_INVALID_HOLD")
if __name__=="__main__":unittest.main()
