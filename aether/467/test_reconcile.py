import copy,io,json,unittest,zipfile
from unittest.mock import patch
import reconcile as r
def make_zip(name,value):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(name,r.canonical(value)+b"\n")
    return out.getvalue()
class Tests467(unittest.TestCase):
 def setUp(self):
    self.v465={**r.HOLD,"classification":"LOCAL_TRANSACTION_HISTORY_VALID_HOLD","head_sha256":r.GENESIS,"quarantined_count":0,"conflict_count":0,"accepted_witness_count":0}
    self.v466={**r.HOLD,"classification":"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD","head_sha256":r.GENESIS,"quarantined_count":0,"conflict_count":0,"accepted_witness_count":0,"independent_storage_custody_verified":False}
    self.z465=make_zip("transaction.json",self.v465)
    self.z466=make_zip("recovery.json",self.v466)
    self.pins=copy.deepcopy(r.EXPECTED)
    for label,data in (("aether465",self.z465),("aether466",self.z466)):
        self.pins[label]["zip_sha256"]=r.sha(data)
 def examine(self,external=None):
    with patch.object(r,"EXPECTED",self.pins):
        return r.reconcile(self.z465,self.z466,external)
 def refresh(self,label,record):
    member=self.pins[label]["member"]
    z=make_zip(member,record)
    if label=="aether465":self.z465=z
    else:self.z466=z
    self.pins[label]["zip_sha256"]=r.sha(z)
 def test_valid_pinned_sources(self):
    v=self.examine();self.assertEqual(v["classification"],"TWO_ORIGINAL_RECOVERY_RECEIPTS_RECONCILED_GITHUB_HOLD")
    self.assertEqual(v["accepted_witness_count"],0)
 def test_one_wrong_zip(self):
    self.z465=b"wrong"
    self.assertEqual(self.examine()["aether465_status"],"ARCHIVE_DIGEST_FORK_HOLD")
 def test_missing_receipt(self):
    self.assertEqual(r.inspect_zip("aether466",None)[0],"ARCHIVE_BYTES_UNOBSERVED_HOLD")
 def test_member_name_fork(self):
    self.z466=make_zip("other.json",self.v466);self.pins["aether466"]["zip_sha256"]=r.sha(self.z466)
    self.assertEqual(self.examine()["aether466_status"],"ARCHIVE_MEMBER_IDENTITY_FORK_HOLD")
 def test_historical_head_fork(self):
    self.v466["head_sha256"]="f"*64;self.refresh("aether466",self.v466)
    self.assertEqual(self.examine()["classification"],"RECOVERY_ANCESTRY_OR_STORAGE_AUTHORITY_FORK_HOLD")
 def test_history_rewrite(self):
    self.v465["quarantined_count"]=1;self.refresh("aether465",self.v465)
    self.assertEqual(self.examine()["classification"],"RECOVERY_ANCESTRY_OR_STORAGE_AUTHORITY_FORK_HOLD")
 def test_governance_fork(self):
    self.v465["operational_authority"]="ACCEPT";self.refresh("aether465",self.v465)
    self.assertEqual(self.examine()["aether465_status"],"ARCHIVE_MEMBER_GOVERNANCE_FORK_HOLD")
 def test_independent_claim_fork(self):
    self.v466["independent_storage_custody_verified"]=True;self.refresh("aether466",self.v466)
    self.assertEqual(self.examine()["classification"],"RECOVERY_ANCESTRY_OR_STORAGE_AUTHORITY_FORK_HOLD")
 def test_unanchored_external_claim(self):
    self.assertEqual(self.examine({"storage":"external"})["classification"],"UNANCHORED_EXTERNAL_STORAGE_CLAIM_QUARANTINED_HOLD")
 def test_no_mutation(self):
    a,b=self.z465,self.z466;self.examine();self.assertEqual((a,b),(self.z465,self.z466))
 def test_originals_distinct(self):
    v=self.examine();self.assertNotEqual(v["original_465_member_sha256"],v["original_466_member_sha256"])
 def test_hold(self):
    v=self.examine();self.assertEqual(v["operational_authority"],"HOLD");self.assertFalse(v["independent_custody_verified"])
if __name__=="__main__":unittest.main()
