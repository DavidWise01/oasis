import copy,datetime,unittest
from provider_retention_authorization import capture,qualify,validate,read_retention,management_history,sha_obj
UTC=datetime.timezone.utc
class FakeS3:
    def __init__(self):
        self.owner="123456789012";self.version="version-318";self.mode="COMPLIANCE"
        self.legal="ON";self.until=datetime.datetime(2032,1,1,tzinfo=UTC)
        self.calls=[]
    def head_object(self,**kw):
        self.calls.append(("head",kw))
        return {"VersionId":self.version,"ObjectLockMode":self.mode,
                "ObjectLockRetainUntilDate":self.until}
    def get_object_retention(self,**kw):
        self.calls.append(("retention",kw))
        return {"Retention":{"Mode":self.mode,"RetainUntilDate":self.until}}
    def get_object_legal_hold(self,**kw):
        self.calls.append(("hold",kw))
        return {"LegalHold":{"Status":self.legal}}
class FakeSTS:
    def __init__(self):self.account="987654321098"
    def get_caller_identity(self):return {"Account":self.account}
class FakeCT:
    def __init__(self):self.events=[];self.token=None;self.calls=[]
    def lookup_events(self,**kw):
        self.calls.append(kw);return {"Events":self.events,"NextToken":self.token}
class AETHER318Tests(unittest.TestCase):
    def setUp(self):
        self.plan={"schema":"AETHER-318/plan-v1","region":"us-east-1",
                   "expected_bucket_owner":"123456789012",
                   "custodian_account_claim":"987654321098",
                   "source_317_highwater_sha256":"a"*64,
                   "objects":[{"bucket":"custody-318","key":"immutable/receipt.json",
                     "version":"version-318","minimum_retain_until":"2030-01-01T00:00:00Z",
                     "required_mode":"COMPLIANCE"}],
                   "trail_name":"custodian-trail-318",
                   "history_start":"2026-11-25T00:00:00Z",
                   "history_end":"2026-11-27T00:00:00Z",
                   "management_event_names":["PutEventSelectors","UpdateTrail","StopLogging"],
                   "expected_controller_distinct":True}
        self.s3=FakeS3();self.sts=FakeSTS();self.ct=FakeCT()
    def record(self):return capture(self.plan,self.s3,self.ct,self.sts)
    def test_read_only_retention_calls(self):
        rec=self.record()
        self.assertEqual([name for name,_ in self.s3.calls],["head","retention","hold"])
        self.assertTrue(all(call["VersionId"]=="version-318" for _,call in self.s3.calls))
    def test_expected_bucket_owner_all_requests(self):
        self.record()
        self.assertTrue(all(kw["ExpectedBucketOwner"]=="123456789012" for _,kw in self.s3.calls))
    def test_record_qualification_keeps_hold(self):
        out=qualify(self.plan,self.record(),"a"*64)
        self.assertTrue(out["native_retention_claims_consistent"])
        self.assertFalse(out["independent_custody_verified"])
    def test_source_highwater_mismatch(self):
        with self.assertRaisesRegex(ValueError,"EXTERNAL_HIGHWATER_MISMATCH"):
            qualify(self.plan,self.record(),"f"*64)
    def test_expired_retention(self):
        self.s3.until=datetime.datetime(2029,1,1,tzinfo=UTC)
        with self.assertRaisesRegex(ValueError,"RETENTION_DATE_CONFLICT"):self.record()
    def test_governance_mode_rejected(self):
        self.s3.mode="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"COMPLIANCE_RETENTION_NOT_OBSERVED"):self.record()
    def test_legal_hold_removed(self):
        self.s3.legal="OFF"
        with self.assertRaisesRegex(ValueError,"LEGAL_HOLD_NOT_ON"):self.record()
    def test_missing_version(self):
        self.s3.version="different"
        with self.assertRaisesRegex(ValueError,"OBJECT_VERSION_CHANGED"):self.record()
    def test_custodian_account_changed(self):
        self.sts.account="111111111111"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_ACCOUNT_CHANGED"):self.record()
    def test_shared_owner_custodian_rejected(self):
        self.plan["custodian_account_claim"]="123456789012"
        with self.assertRaisesRegex(ValueError,"SAME_ACCOUNT_CONTROLLER"):self.record()
    def test_unversioned_rejected(self):
        self.plan["objects"][0]["version"]="null"
        with self.assertRaisesRegex(ValueError,"VERSION_OR_DUPLICATE_INVALID"):self.record()
    def test_malformed_account(self):
        self.plan["expected_bucket_owner"]="bad"
        with self.assertRaisesRegex(ValueError,"OWNER_INVALID"):self.record()
    def test_event_management_only(self):
        when=datetime.datetime(2026,11,26,tzinfo=UTC)
        self.ct.events=[{"EventId":"e318","EventName":"PutEventSelectors",
            "EventTime":when,"CloudTrailEvent":'{"eventSource":"cloudtrail.amazonaws.com"}'}]
        self.assertEqual(len(self.record()["management_events"]),1)
    def test_unexpected_event_source_rejected(self):
        when=datetime.datetime(2026,11,26,tzinfo=UTC)
        self.ct.events=[{"EventId":"e318","EventName":"PutEventSelectors",
            "EventTime":when,"CloudTrailEvent":'{"eventSource":"s3.amazonaws.com"}'}]
        with self.assertRaisesRegex(ValueError,"MANAGEMENT_EVENT_SOURCE_INVALID"):self.record()
    def test_lookup_pagination_cycle(self):
        self.ct.token="repeat"
        with self.assertRaisesRegex(ValueError,"EVENTS_PAGINATION_CYCLE"):self.record()
    def test_duplicate_events_rejected(self):
        when=datetime.datetime(2026,11,26,tzinfo=UTC)
        x={"EventId":"e318","EventName":"UpdateTrail","EventTime":when,
           "CloudTrailEvent":'{"eventSource":"cloudtrail.amazonaws.com"}'}
        self.ct.events=[x,x]
        with self.assertRaisesRegex(ValueError,"REPEATED_EVENT_ID"):self.record()
    def test_lookup_out_of_90_day_range(self):
        self.plan["history_start"]="2025-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"LOOKUP_EVENTS_OUTSIDE_89_DAY_SAFETY_WINDOW"):self.record()
    def test_record_owner_tamper(self):
        rec=self.record();rec["custodian_calling_account"]="000000000000"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_CALLER_CHANGED"):
            qualify(self.plan,rec,"a"*64)
    def test_retention_downgrade_in_saved_record(self):
        rec=self.record();rec["retention_rows"][0]["mode"]="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"RETENTION_WEAKENED"):
            qualify(self.plan,rec,"a"*64)
    def test_missing_history_never_claims_coverage(self):
        out=qualify(self.plan,self.record(),"a"*64)
        self.assertEqual(out["history_management_event_count"],0)
        self.assertFalse(out["historical_selector_coverage_verified"])
if __name__=="__main__":unittest.main()
