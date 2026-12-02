import io,json,unittest,copy,zipfile
from unittest.mock import patch
import parity as q
def makezip(name,data):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:z.writestr(name,q.canonical(data)+b"\n")
    return buf.getvalue()
class Parity468(unittest.TestCase):
 def setUp(self):
    self.a={**q.HOLD,"classification":q.PINS["465"]["classification"],"head_sha256":q.GENESIS,"accepted_witness_count":0,"quarantined_count":0}
    self.b={**q.HOLD,"classification":q.PINS["466"]["classification"],"head_sha256":q.GENESIS,"accepted_witness_count":0,"quarantined_count":0}
    self.c={**q.HOLD,"classification":q.PINS["467"]["classification"],"original_head_sha256":q.GENESIS,"accepted_witness_count":0,"historical_originals_amended":False,"independent_external_storage_observed":False}
    self.pins=copy.deepcopy(q.PINS);self.refresh()
 def refresh(self):
    self.raw={"465":makezip("transaction.json",self.a),"466":makezip("recovery.json",self.b)}
    self.c["original_465_zip_sha256"]=q.sha(self.raw["465"])
    self.c["original_466_zip_sha256"]=q.sha(self.raw["466"])
    self.c["original_465_member_sha256"]=q.sha(q.canonical(self.a)+b"\n")
    self.c["original_466_member_sha256"]=q.sha(q.canonical(self.b)+b"\n")
    self.raw["467"]=makezip("reconciliation.json",self.c)
    for k,v in self.raw.items():self.pins[k]["zip"]=q.sha(v)
 def check(self):
    with patch.object(q,"PINS",self.pins):return q.compare(self.raw)
 def test_valid_three_archives(self):
    v=self.check();self.assertEqual(v["classification"],"THREE_ORIGINAL_ARCHIVES_CROSS_RUN_PARITY_GITHUB_HOLD")
 def test_disappearance(self):
    self.raw["466"]=None
    self.assertEqual(self.check()["classification"],"CROSS_RUN_SOURCE_PARITY_BLOCKED_HOLD")
    self.assertEqual(self.check()["source_status"]["466"],"SOURCE_DISAPPEARED_HOLD")
 def test_mutation(self):
    self.raw["465"]=b"changed"
    self.assertEqual(self.check()["source_status"]["465"],"SOURCE_ZIP_MUTATED_OR_FORKED_HOLD")
 def test_missing_source_set(self):
    self.assertEqual(q.compare({})["classification"],"SOURCE_SET_INCOMPLETE_HOLD")
 def test_classification_fork(self):
    self.c["classification"]="FAKE";self.refresh()
    self.assertEqual(self.check()["source_status"]["467"],"SOURCE_CLASSIFICATION_FORK_HOLD")
 def test_member_ancestry_fork(self):
    self.c["original_465_member_sha256"]="0"*64
    self.raw["467"]=makezip("reconciliation.json",self.c);self.pins["467"]["zip"]=q.sha(self.raw["467"])
    self.assertEqual(self.check()["classification"],"CROSS_RUN_MEMBER_ANCESTRY_FORK_HOLD")
 def test_wrong_genesis(self):
    self.b["head_sha256"]="f"*64;self.refresh()
    self.assertEqual(self.check()["classification"],"CROSS_RUN_MEMBER_ANCESTRY_FORK_HOLD")
 def test_accepted_witness_fork(self):
    self.a["accepted_witness_count"]=1;self.refresh()
    self.assertEqual(self.check()["classification"],"ACCEPTED_WITNESS_COUNT_FORK_HOLD")
 def test_original_amendment(self):
    self.c["historical_originals_amended"]=True;self.refresh()
    self.assertEqual(self.check()["classification"],"STORAGE_OR_HISTORY_FORK_HOLD")
 def test_github_not_independent(self):
    v=self.check();self.assertFalse(v["independent_custody_verified"])
    self.assertFalse(v["independent_external_retention_verified"]);self.assertEqual(v["distinct_custody_domains"],1)
 def test_deterministic(self):
    self.assertEqual(self.check(),self.check())
 def test_inputs_unchanged(self):
    original=copy.deepcopy(self.raw);self.check();self.assertEqual(original,self.raw)
if __name__=="__main__":unittest.main()
