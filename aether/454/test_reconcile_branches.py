import io,json,unittest,zipfile
from unittest.mock import patch
import reconcile_branches as r

def archive(name, record):
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w") as z:z.writestr(name,json.dumps(record))
    return output.getvalue()

class Test454(unittest.TestCase):
    def setUp(self):
        self.old={**r.prior.HOLD,"classification":r.EXPECTED_445,"error_type":"AttributeError"}
        self.new={**r.recovered.HOLD,"classification":"ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD"}
        self.z445=archive("diagnostic.json",self.old)
        self.z444=archive("blocker.json",self.new)
    def check(self,old=None,new=None):
        z1=self.z445 if old is None else old
        z2=self.z444 if new is None else new
        with patch.object(r,"digest",side_effect=lambda v:
                "f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8" if v==z1 else
                "58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3"),\
             patch.object(r.recovered,"PIN_ZIP",r.recovered.sha(z2)),\
             patch.object(r.recovered,"PIN_JSON",r.recovered.sha(json.dumps(self.new).encode())):
            return r.assess(z1,z2)
    def test_missing(self):
        self.assertEqual(r.assess(None,None)["classification"],"SOURCE_ARCHIVE_UNOBSERVED_HOLD")
    def test_reconciled(self):
        value=self.check()
        self.assertEqual(value["classification"],"PARALLEL_HISTORICAL_OBSERVATIONS_RECONCILED_GITHUB_HOLD")
        self.assertFalse(value["historical_445_amended"])
    def test_source_identity_not_invented(self):
        self.old["source_444_run_id"]=r.recovered.RUN_ID
        self.z445=archive("diagnostic.json",self.old)
        self.assertEqual(self.check()["classification"],"HISTORICAL_445_RECORD_FORK_HOLD")
    def test_old_archive_invalid(self):
        self.assertEqual(r.assess(b"bad",self.z444)["classification"],"HISTORICAL_445_ARCHIVE_INVALID_HOLD")
    def test_different_classification(self):
        self.old["classification"]="SUCCESS"
        self.z445=archive("diagnostic.json",self.old)
        self.assertEqual(self.check()["classification"],"HISTORICAL_445_RECORD_FORK_HOLD")
    def test_custody_never_upgrades(self):
        value=self.check()
        self.assertEqual(value["distinct_custody_domains"],1)
        self.assertFalse(value["independent_custody_verified"])
        self.assertEqual(value["operational_authority"],"HOLD")

if __name__=="__main__":unittest.main()
