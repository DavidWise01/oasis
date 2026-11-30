import unittest
from chronology import sha,qualify,assess,instant
class Chronology374(unittest.TestCase):
 def setUp(self):
  self.plan={"schema":"AETHER-374/chronology-v1",
    "checkpoint_sha256":"a"*64,"log_key_sha256":"b"*64,
    "source_ids":["archive-a","archive-b","archive-c"],
    "earliest_acceptable_utc_claim":"2026-11-01T00:00:00Z",
    "challenge_sha256":"0"*64}
  self.checkpoint={"schema":"AETHER-374/checkpoint-v1",
    "checkpoint_sha256":"a"*64,"log_key_sha256":"b"*64,
    "canonical_body_sha256":"c"*64,
    "published_utc_claim":"2026-11-10T10:00:00Z"}
  self.challenge={"schema":"AETHER-374/challenge-v1",
    "event_id":"synthetic-claim",
    "event_utc_claim":"2026-11-20T12:00:00Z",
    "checkpoint_sha256":"a"*64}
  self.plan["challenge_sha256"]=sha(self.challenge)
  self.pin=sha(self.plan)
  self.records=[{"source_id":n,"checkpoint_sha256":"a"*64,
    "log_key_sha256":"b"*64,"body_sha256":"c"*64,
    "observed_utc_claim":"2026-11-15T12:00:00Z",
    "custodian_claim":"synthetic-"+n,
    "receipt_sha256":"%064x"%(i+1)}
    for i,n in enumerate(self.plan["source_ids"])]
 def check(self):return qualify(self.plan,self.pin,self.checkpoint,self.records,self.challenge)
 def reject(self,why):
  with self.assertRaisesRegex(ValueError,why):self.check()
 def reset_pin(self):self.pin=sha(self.plan)
 def test_good_claims_still_hold(self):
  x=self.check()
  self.assertTrue(x["synthetic_chronology_consistent"])
  self.assertFalse(x["trusted_timestamp_verified"])
  self.assertEqual(x["operational_authority"],"HOLD")
 def test_plan_pin_changed(self):
  self.pin="f"*64;self.reject("PLAN_PIN_CHANGED")
 def test_checkpoint_digest_changed(self):
  self.checkpoint["checkpoint_sha256"]="f"*64;self.reject("CHECKPOINT_BINDING")
 def test_log_key_changed(self):
  self.records[0]["log_key_sha256"]="f"*64;self.reject("CUSTODY_FORK")
 def test_body_digest_changed(self):
  self.records[0]["body_sha256"]="f"*64;self.reject("CUSTODY_FORK")
 def test_before_floor(self):
  self.checkpoint["published_utc_claim"]="2026-10-31T23:59:59Z"
  self.reject("CHECKPOINT_NOT_PRE_EVENT")
 def test_published_at_event(self):
  self.checkpoint["published_utc_claim"]=self.challenge["event_utc_claim"]
  self.reject("CHECKPOINT_NOT_PRE_EVENT")
 def test_published_after_event(self):
  self.checkpoint["published_utc_claim"]="2026-11-21T00:00:00Z"
  self.reject("CHECKPOINT_NOT_PRE_EVENT")
 def test_observation_before_publication(self):
  self.records[0]["observed_utc_claim"]="2026-11-09T00:00:00Z"
  self.reject("OBSERVATION_NOT_PRE_EVENT")
 def test_observation_at_event(self):
  self.records[0]["observed_utc_claim"]=self.challenge["event_utc_claim"]
  self.reject("OBSERVATION_NOT_PRE_EVENT")
 def test_observation_after_event(self):
  self.records[0]["observed_utc_claim"]="2026-11-23T00:00:00Z"
  self.reject("OBSERVATION_NOT_PRE_EVENT")
 def test_duplicate_source(self):
  self.records[1]["source_id"]="archive-a";self.reject("SOURCE_DUPLICATE_OR_UNKNOWN")
 def test_unknown_source(self):
  self.records[1]["source_id"]="stranger";self.reject("SOURCE_DUPLICATE_OR_UNKNOWN")
 def test_missing_record(self):
  self.records.pop();self.reject("THREE_CUSTODY_RECORDS")
 def test_bad_receipt(self):
  self.records[0]["receipt_sha256"]="broken";self.reject("RECEIPT_DIGEST")
 def test_challenge_tampered(self):
  self.challenge["event_utc_claim"]="2026-11-19T00:00:00Z"
  self.reject("CHALLENGE_PIN_CHANGED")
 def test_impossible_date(self):
  self.challenge["event_utc_claim"]="2026-02-30T09:00:00Z"
  self.plan["challenge_sha256"]=sha(self.challenge);self.reset_pin()
  self.reject("IMPOSSIBLE_TIME")
 def test_invalid_source_roster(self):
  self.plan["source_ids"][1]="archive-a";self.reset_pin()
  self.reject("SOURCE_ROSTER")
 def test_coherent_repin_unfixed_pin(self):
  self.checkpoint["checkpoint_sha256"]="d"*64
  self.challenge["checkpoint_sha256"]="d"*64
  for r in self.records:r["checkpoint_sha256"]="d"*64
  self.plan["checkpoint_sha256"]="d"*64
  self.plan["challenge_sha256"]=sha(self.challenge);self.reset_pin()
  x=self.check()
  self.assertTrue(x["synthetic_chronology_consistent"])
  self.assertFalse(x["independent_custody_verified"])
 def test_coherent_repin_fixed_pin_rejected(self):
  self.plan["checkpoint_sha256"]="d"*64
  self.reject("PLAN_PIN_CHANGED")
 def test_quarantine(self):
  x=assess({},self.pin,self.checkpoint,self.records,self.challenge)
  self.assertEqual(x["classification"],"QUARANTINE_HOLD")
  self.assertFalse(x["physical_act_allowed"])
if __name__=="__main__":unittest.main()
