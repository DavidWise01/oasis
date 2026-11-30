import copy,unittest
from provenance import classify,assess,sha
class Provenance369(unittest.TestCase):
 def setUp(self):
  self.manifest={"schema":"AETHER-369/provenance-v1",
   "checkpoint_sha256":"a"*64,"log_key_sha256":"b"*64,
   "anchor_id":"synthetic-pin-369","sources":["mirror-a","mirror-b","mirror-c"],
   "cutoff_utc_claim":"2026-11-29T12:00:00Z"}
  self.pin=sha(self.manifest)
  self.records=[self.record(i) for i in range(3)]
 def record(self,i):
  return {"source_id":self.manifest["sources"][i],"status":"PRESENT",
   "checkpoint_sha256":"a"*64,"log_key_sha256":"b"*64,
   "retrieved_utc_claim":"2026-11-29T13:00:00Z",
   "receipt_sha256":"%064x"%(i+1),"operator_claim":"synthetic-operator-"+str(i)}
 def absent(self,i,status):
  r=self.records[i];r["status"]=status
  for k in ("checkpoint_sha256","log_key_sha256","retrieved_utc_claim",
            "receipt_sha256","operator_claim"):r[k]=None
 def run_check(self):return classify(self.manifest,self.pin,self.records)
 def reject(self,message):
  with self.assertRaisesRegex(ValueError,message):self.run_check()
 def test_complete_export_hold(self):
  x=self.run_check()
  self.assertEqual(x["classification"],"SELF_REPORTED_MATCH_HOLD")
  self.assertFalse(x["independent_custody_verified"])
 def test_missing_record(self):
  self.records.pop()
  self.assertEqual(self.run_check()["classification"],"EVIDENCE_MISSING_HOLD")
 def test_unavailable_record(self):
  self.absent(0,"REMOTE_UNAVAILABLE")
  self.assertEqual(self.run_check()["classification"],"REMOTE_UNAVAILABLE_HOLD")
 def test_invalid_record(self):
  self.absent(0,"INVALID")
  self.assertEqual(self.run_check()["classification"],"EVIDENCE_INVALID_HOLD")
 def test_missing_explicit(self):
  self.absent(0,"MISSING")
  self.assertEqual(self.run_check()["classification"],"EVIDENCE_MISSING_HOLD")
 def test_conflicting_checkpoint(self):
  self.records[0]["checkpoint_sha256"]="c"*64
  self.reject("PRESENT_DIGEST_CONFLICT")
 def test_conflicting_log_key(self):
  self.records[0]["log_key_sha256"]="c"*64
  self.reject("PRESENT_DIGEST_CONFLICT")
 def test_bad_anchor_pin(self):
  self.pin="f"*64;self.reject("ANCHOR_PIN_CHANGED")
 def test_manifest_repin_without_anchor(self):
  self.manifest["checkpoint_sha256"]="f"*64
  self.reject("ANCHOR_PIN_CHANGED")
 def test_duplicate_source(self):
  self.records[1]["source_id"]="mirror-a";self.reject("SOURCE_REUSED_OR_UNKNOWN")
 def test_unknown_source(self):
  self.records[0]["source_id"]="unlisted";self.reject("SOURCE_REUSED_OR_UNKNOWN")
 def test_invalid_status(self):
  self.records[0]["status"]="OK";self.reject("STATUS_UNKNOWN")
 def test_nonpresent_payload(self):
  self.absent(0,"MISSING");self.records[0]["receipt_sha256"]="f"*64
  self.reject("NONPRESENT_PAYLOAD")
 def test_invalid_receipt_digest(self):
  self.records[0]["receipt_sha256"]="broken";self.reject("RECEIPT_DIGEST")
 def test_invalid_time(self):
  self.records[0]["retrieved_utc_claim"]="yesterday";self.reject("RETRIEVAL_FORMAT")
 def test_duplicate_roster(self):
  self.manifest["sources"][1]="mirror-a";self.pin=sha(self.manifest)
  self.reject("SOURCE_ROSTER")
 def test_all_inputs_repin_counterexample(self):
  for r in self.records:r["checkpoint_sha256"]="d"*64
  self.manifest["checkpoint_sha256"]="d"*64
  self.pin=sha(self.manifest)
  x=self.run_check()
  self.assertTrue(x["export_consistency_only"])
  self.assertFalse(x["historical_finality_verified"])
 def test_no_authority(self):
  x=self.run_check()
  self.assertEqual(x["operational_authority"],"HOLD")
  self.assertFalse(x["physical_act_allowed"])
 def test_quarantine(self):
  x=assess({},self.pin,self.records)
  self.assertEqual(x["classification"],"QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
