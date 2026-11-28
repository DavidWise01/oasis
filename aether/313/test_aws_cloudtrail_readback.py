import base64,copy,datetime,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"312"))
from test_cloudtrail_key_provenance import TestCloudTrail312
from aws_cloudtrail_readback import acquire,reconcile,sha,canon,selector_allows_read
UTC=datetime.timezone.utc
def dt(x):return datetime.datetime.fromtimestamp(x,tz=UTC)
class Client:
    def __init__(self,owner,keys,digests):
        self.owner=owner;self.keys=keys;self.digests=digests
        self.status={"IsLogging":True,"LatestDigestDeliveryTime":datetime.datetime(2026,11,28,19,tzinfo=UTC)}
        self.selectors={"AdvancedEventSelectors":[{"FieldSelectors":[
            {"Field":"eventCategory","Equals":["Data"]},
            {"Field":"resources.type","Equals":["AWS::S3::Object"]},
            {"Field":"eventName","Equals":["GetObject"]},
            {"Field":"resources.ARN","StartsWith":["arn:aws:s3:::archive-312/"]}]}]}
    def get_caller_identity(self):return {"Account":self.owner}
    def list_public_keys(self,**kw):
        if "StartTime" not in kw or "EndTime" not in kw:raise AssertionError("missing bounds")
        return self.keys
    def get_trail_status(self,Name):return self.status
    def get_event_selectors(self,TrailName):return self.selectors
    def head_object(self,Bucket,Key,ExpectedBucketOwner):
        if ExpectedBucketOwner!=self.owner:raise ValueError("EXPECTED_OWNER_CHANGED")
        entry=next(d for d in self.digests if d["expected_s3_key"]==Key)
        return {"Metadata":{"signature":entry["metadata_signature_hex"]},
                "VersionId":"v-313","ResponseMetadata":{"RequestId":"mock-request313"}}
class AWSReadback313(unittest.TestCase):
    def setUp(self):
        fixture=TestCloudTrail312()
        fixture.setUp()
        self.bundle=fixture.bundle
        self.bundle["list_public_keys"]={"region":"us-east-1","PublicKeyList":[],"NextToken":None}
        self.owner="123456789012";self.region="us-east-1";self.trail="arn:aws:cloudtrail:us-east-1:123456789012:trail/audit313"
        self.keys={"PublicKeyList":[{"Fingerprint":fixture.fp,
             "Value":base64.b64decode(fixture.pem64),
             "ValidityStartTime":dt(1790000000.0),"ValidityEndTime":dt(1830000000.0)}]}
        self.client=Client(self.owner,self.keys,self.bundle["digests"])
    def capture(self):
        return acquire(self.bundle,self.trail,self.region,self.owner,
                       self.client,self.client,self.client)
    def test_read_only_capture_and_offline_integrity(self):
        record=self.capture()
        result=reconcile(self.bundle,record)
        self.assertTrue(result["offline_crypto_verified_against_claimed_aws_keys"])
        self.assertFalse(result["aws_origin_independently_authenticated"])
    def test_two_digest_metadata_entries(self):
        self.assertEqual(len(self.capture()["digest_metadata"]),2)
    def test_aws_region_conflict(self):
        with self.assertRaisesRegex(ValueError,"REGION_OR_OWNER_INVALID"):
            acquire(self.bundle,self.trail,"us-west-2",self.owner,
                    self.client,self.client,self.client)
    def test_account_identity_conflict(self):
        self.client.owner="999999999999"
        with self.assertRaisesRegex(ValueError,"CALLING_ACCOUNT_CHANGED"):self.capture()
    def test_incomplete_pagination(self):
        self.keys["NextToken"]="token"
        with self.assertRaisesRegex(ValueError,"KEY_LIST_PAGINATION_INCOMPLETE"):self.capture()
    def test_not_logging(self):
        self.client.status["IsLogging"]=False
        with self.assertRaisesRegex(ValueError,"TRAIL_LOGGING_OR_DIGEST_DELIVERY_ERROR"):self.capture()
    def test_digest_delivery_error(self):
        self.client.status["LatestDigestDeliveryError"]="AccessDenied"
        with self.assertRaisesRegex(ValueError,"TRAIL_LOGGING_OR_DIGEST_DELIVERY_ERROR"):self.capture()
    def test_stale_digest_delivery(self):
        self.client.status["LatestDigestDeliveryTime"]=datetime.datetime(2026,11,28,15,tzinfo=UTC)
        with self.assertRaisesRegex(ValueError,"DIGEST_DELIVERY_BEHIND_DIGEST_END"):self.capture()
    def test_selector_missing(self):
        self.client.selectors={"EventSelectors":[]}
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_SELECTOR_NOT_ESTABLISHED"):self.capture()
    def test_write_only_selector_rejected(self):
        self.client.selectors={"EventSelectors":[{"ReadWriteType":"WriteOnly",
          "DataResources":[{"Type":"AWS::S3::Object","Values":["arn:aws:s3:::archive-312/"]}]}]}
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_SELECTOR_NOT_ESTABLISHED"):self.capture()
    def test_wrong_object_selector(self):
        self.client.selectors["AdvancedEventSelectors"][0]["FieldSelectors"][3]["StartsWith"]=[
            "arn:aws:s3:::unrelated/"]
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_SELECTOR_NOT_ESTABLISHED"):self.capture()
    def test_missing_digest_metadata_signature(self):
        original=self.client.head_object
        def broken(**kw):
            result=original(**kw);result["Metadata"]={};return result
        self.client.head_object=broken
        with self.assertRaisesRegex(ValueError,"S3_DIGEST_SIGNATURE_METADATA_MISSING"):self.capture()
    def test_changed_digest_metadata_signature(self):
        original=self.client.head_object
        def broken(**kw):
            result=original(**kw);result["Metadata"]["signature"]="0"*512;return result
        self.client.head_object=broken
        with self.assertRaisesRegex(ValueError,"S3_DIGEST_METADATA_SIGNATURE_CHANGED"):self.capture()
    def test_readback_evidence_replacement(self):
        record=self.capture();record["digest_metadata"][0]["signature_hex"]="f"*512
        with self.assertRaisesRegex(ValueError,"S3_DIGEST_METADATA_BINDING_CHANGED"):
            reconcile(self.bundle,record)
    def test_readback_key_replacement(self):
        record=self.capture()
        record["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="b"*32
        with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):
            reconcile(self.bundle,record)
    def test_readback_source_bundle_changed(self):
        record=self.capture();self.bundle["account_id"]="999999999999"
        with self.assertRaisesRegex(ValueError,"BUNDLE_PIN_CHANGED"):
            reconcile(self.bundle,record)
    def test_readback_stale_delivery_detected(self):
        record=self.capture();record["latest_digest_delivery_time"]="2026-11-28T15:00:00Z"
        with self.assertRaisesRegex(ValueError,"DIGEST_DELIVERY_TOO_EARLY"):
            reconcile(self.bundle,record)
    def test_manual_data_event_coverage_unproven(self):
        result=reconcile(self.bundle,self.capture())
        self.assertFalse(result["complete_data_event_coverage_verified"])
    def test_hold_never_releases(self):
        result=reconcile(self.bundle,self.capture())
        self.assertFalse(result["physical_act_allowed"])
        self.assertEqual(result["physical_qualification_percent"],0)
if __name__=="__main__":unittest.main()
