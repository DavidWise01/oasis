import io,json,unittest,zipfile
from unittest.mock import patch
import reproduce as r

def makezip(name,data):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:z.writestr(name,json.dumps(data))
    return out.getvalue()

class Test461(unittest.TestCase):
    def setUp(self):
        self.prior={**r.HOLD,"classification":r.PREVIOUS,"source_commitment":r.COMMITMENT}
        self.a=makezip("blocker.json",{"operational_authority":"HOLD","classification":"ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD"})
        self.b=makezip("diagnostic.json",{"operational_authority":"HOLD","classification":"LIVE_444_ACQUISITION_UNAVAILABLE_HOLD"})
    def test_missing_previous(self):
        self.assertEqual(r.verify({},self.a,self.b)["classification"],"AETHER460_RECEIPT_UNQUALIFIED_HOLD")
    def test_previous_immutable(self):
        old=self.prior.copy()
        r.verify(self.prior,self.a,self.b)
        self.assertEqual(old,self.prior)
    def test_original_commitment_fork(self):
        self.prior["source_commitment"]="b"*64
        self.assertEqual(r.verify(self.prior,self.a,self.b)["classification"],"AETHER460_SOURCE_COMMITMENT_FORK_HOLD")
    def test_governance_fork(self):
        self.prior["physical_act_allowed"]=True
        self.assertEqual(r.verify(self.prior,self.a,self.b)["classification"],"AETHER460_GOVERNANCE_FORK_HOLD")
    def test_invalid_original_zip(self):
        self.assertEqual(r.inspect_source("aether444",b"other"),"SOURCE_ZIP_HASH_FORK_HOLD")
    def test_missing_archive(self):
        self.assertEqual(r.inspect_source("aether445",None),"SOURCE_ZIP_UNOBSERVED_HOLD")
    def test_both_pins_reproduce_without_external_custody(self):
        pins={k:v.copy() for k,v in r.SOURCES.items()}
        for name,z in (("aether444",self.a),("aether445",self.b)):
            with zipfile.ZipFile(io.BytesIO(z)) as archive:
                member=archive.read(pins[name]["member"])
            pins[name]["zip_sha256"]=r.digest(z)
            pins[name]["member_sha256"]=r.digest(member)
        with patch.object(r,"SOURCES",pins):
            result=r.verify(self.prior,self.a,self.b)
        self.assertEqual(result["classification"],"FOUR_HISTORICAL_DIGESTS_REPRODUCED_GITHUB_HOLD")
        self.assertEqual(result["distinct_custody_domains"],1)
        self.assertFalse(result["independent_custody_verified"])
        self.assertFalse(result["historical_445_amended"])
    def test_one_branch_fork(self):
        out=r.verify(self.prior,self.a,b"bad")
        self.assertEqual(out["classification"],"HISTORICAL_ARCHIVE_REPRODUCTION_BLOCKED_HOLD")
        self.assertEqual(out["operational_authority"],"HOLD")

if __name__=="__main__":unittest.main()
