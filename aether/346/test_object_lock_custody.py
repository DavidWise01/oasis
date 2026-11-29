import datetime,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"345"))
from test_signed_event_coverage import SignedEventCoverage345
from object_lock_custody import capture,verify_saved,qualify,sha
UTC=datetime.timezone.utc
class STS:
 def __init__(self,account):self.account=account
 def get_caller_identity(self):return {"Account":self.account}
class S3:
 def __init__(self):self.calls=[];self.mode="COMPLIANCE";self.hold="ON";self.days=365
 def get_object_retention(self,**kw):
  self.calls.append(("retention",kw))
  return {"Retention":{"Mode":self.mode,
     "RetainUntilDate":datetime.datetime(2026,11,29,tzinfo=UTC)+datetime.timedelta(days=self.days)},
    "ResponseMetadata":{"RequestId":"synthetic-retention-346"}}
 def get_object_legal_hold(self,**kw):
  self.calls.append(("legal-hold",kw))
  return {"LegalHold":{"Status":self.hold},
    "ResponseMetadata":{"RequestId":"synthetic-hold-346"}}
class LockCustody346(unittest.TestCase):
 def setUp(self):
  f=SignedEventCoverage345();f.setUp();self.f=f
  s=f.source
  self.plan={"schema":"AETHER-346/object-lock-v1",
    "source345_plan_sha256":sha(f.plan),"source344_plan_sha256":sha(s.plan),
    "source344_readback_sha256":sha(f.saved),"native_bundle_sha256":sha(f.bundle),
    "expected_account":"111111111111",
    "expected_minimum_retain_until_utc":"2027-03-01T00:00:00Z",
    "require_legal_hold_on":True,"require_compliance_mode":True,"profile":"synthetic346"}
  self.pin=sha(self.plan);self.sts=STS("111111111111");self.s3=S3()
 def capture(self):
  f=self.f
  return capture(self.plan,self.pin,f.plan,f.source.plan,f.saved,
      f.bundle,f.source.f.plan,self.sts,self.s3)
 def check(self,saved=None):
  f=self.f
  return verify_saved(self.plan,self.pin,f.plan,f.source.plan,
     f.saved,f.bundle,f.source.f.plan,self.capture() if saved is None else saved)
 def full(self,saved=None):
  f=self.f;s=f.source;g=s.f
  return qualify(self.plan,self.pin,f.plan,s.plan,g.plan,g.observations,
     g.f.plan,g.f.registration,g.f.f.answers,g.f.transport,
     s.anchor,f.saved,f.bundle,self.capture() if saved is None else saved)
 def test_three_versions_retained(self):
  r=self.check();self.assertTrue(r["object_lock_readback_consistent"])
 def test_full_native_chain_requalified(self):
  r=self.full()
  self.assertTrue(r["signed_event_source_requalified"])
  self.assertEqual(r["selected_data_events_matched"],6)
 def test_hold_never_promoted(self):
  r=self.full();self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["independent_anti_backdating_verified"] if "independent_anti_backdating_verified" in r else r["posthoc_fabrication_excluded"])
 def test_version_id_and_owner_requests(self):
  self.capture()
  for _,kw in self.s3.calls:
   self.assertEqual(kw["ExpectedBucketOwner"],"111111111111")
   self.assertIn(kw["VersionId"],[x["version"] for x in self.f.source.f.plan["objects"]])
 def test_wrong_sts_account(self):
  self.sts.account="999999999999"
  with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.capture()
 def test_compliance_required(self):
  self.s3.mode="GOVERNANCE"
  with self.assertRaisesRegex(ValueError,"COMPLIANCE_RETENTION_REQUIRED"):self.check()
 def test_legal_hold_required(self):
  self.s3.hold="OFF"
  with self.assertRaisesRegex(ValueError,"LEGAL_HOLD_REQUIRED"):self.check()
 def test_retention_too_short(self):
  self.s3.days=10
  with self.assertRaisesRegex(ValueError,"RETENTION_TOO_SHORT"):self.check()
 def test_version_substituted(self):
  row=self.capture();row["records"][0]["version"]="old"
  with self.assertRaisesRegex(ValueError,"RETENTION_VERSION_SUBSTITUTED"):self.check(row)
 def test_capture_pin_replaced(self):
  row=self.capture();row["plan_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"CAPTURE_ANCESTRY_CHANGED"):self.check(row)
 def test_source345_plan_tampered(self):
  self.f.plan["object_event_ids"][0]="forged"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source345_plan_sha256"):self.check()
 def test_missing_provider_request_id(self):
  row=self.capture();row["records"][0]["hold_request_id"]=""
  with self.assertRaisesRegex(ValueError,"PROVIDER_REQUEST_ID_MISSING"):self.check(row)
 def test_missing_retention_record(self):
  row=self.capture();row["records"].pop()
  with self.assertRaisesRegex(ValueError,"THREE_RETENTION_RECORDS_REQUIRED"):self.check(row)
if __name__=="__main__":unittest.main()
