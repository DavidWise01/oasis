import base64,copy,io,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"313"))
from test_aws_cloudtrail_readback import AWSReadback313
from versioned_cloudtrail_objects import capture,verify_saved,command_argv,sha,canonical

class MockS3:
    def __init__(self,payloads,owner):
        self.payloads=payloads;self.owner=owner;self.calls=[]
    def get_object(self,**args):
        self.calls.append(args)
        if args["ExpectedBucketOwner"]!=self.owner:raise ValueError("ACCOUNT_WRONG")
        raw=self.payloads[(args["Bucket"],args["Key"],args["VersionId"])]
        return {"VersionId":args["VersionId"],"Body":io.BytesIO(raw["bytes"]),
                "ContentLength":len(raw["bytes"]),"Metadata":{"signature":raw["signature"]},
                "ResponseMetadata":{"RequestId":"aws-314-synthetic-request"}}

class TestAETHER314(unittest.TestCase):
    def setUp(self):
        fixture=AWSReadback313();fixture.setUp()
        self.bundle=fixture.bundle;self.evidence=fixture.capture()
        self.payloads={};items=[]
        for i,d in enumerate(self.bundle["digests"]):
            raw=base64.b64decode(d["digest_gzip_b64"])
            version="digest-v314-"+str(i)
            items.append({"kind":"digest","bucket":d["expected_s3_bucket"],
                          "key":d["expected_s3_key"],"version":version,
                          "raw_sha256":sha(raw),"raw_length":len(raw)})
            self.payloads[(d["expected_s3_bucket"],d["expected_s3_key"],version)]={
                "bytes":raw,"signature":d["metadata_signature_hex"]}
        lp=self.bundle["log_plan"];raw=base64.b64decode(self.bundle["log_gzip_b64"])
        items.append({"kind":"log","bucket":lp["expected_log_bucket"],
            "key":lp["expected_log_key"],"version":"log-v314",
            "raw_sha256":sha(raw),"raw_length":len(raw)})
        self.payloads[(lp["expected_log_bucket"],lp["expected_log_key"],"log-v314")]={
            "bytes":raw,"signature":None}
        self.plan={"schema":"AETHER-314/plan-v1",
            "region":"us-east-1","account_id":"123456789012",
            "bundle_sha256":sha(canonical(self.bundle)),
            "evidence313_sha256":sha(canonical(self.evidence)),
            "objects":items,
            "validate_logs_trail_arn":"arn:aws:cloudtrail:us-east-1:123456789012:trail/audit313",
            "validate_logs_start":"2026-11-28T15:00:00Z",
            "validate_logs_end":"2026-11-28T18:00:00Z"}
        self.s3=MockS3(self.payloads,self.plan["account_id"])
    def collect(self):return capture(self.plan,self.bundle,self.evidence,self.s3)
    def check(self):return verify_saved(self.plan,self.bundle,self.evidence,self.collect())
    def test_capture_versioned_objects(self):
        result=self.collect()
        self.assertEqual(len(result["entries"]),3)
        self.assertTrue(all("VersionId" in call for call in self.s3.calls))
    def test_verify_exact_byte_and_crypto_parity(self):
        report=self.check()
        self.assertTrue(report["byte_and_crypto_parity"])
        self.assertEqual(report["object_count"],3)
    def test_hold_never_promotes(self):
        report=self.check()
        self.assertFalse(report["physical_act_allowed"])
        self.assertEqual(report["physical_qualification_percent"],0)
    def test_provider_owner_header_bound(self):
        self.collect()
        self.assertTrue(all(call["ExpectedBucketOwner"]=="123456789012" for call in self.s3.calls))
    def test_native_cli_command_not_executed(self):
        command=command_argv(self.plan)
        self.assertEqual(command[:3],["aws","cloudtrail","validate-logs"])
        self.assertIn("--verbose",command)
    def test_digest_version_missing(self):
        self.plan["objects"][0]["version"]="null"
        with self.assertRaisesRegex(ValueError,"UNVERSIONED_OR_ABSOLUTE_OBJECT"):self.collect()
    def test_object_version_changed_during_get(self):
        original=self.s3.get_object
        def wrong(**kw):
            out=original(**kw);out["VersionId"]="substitute";return out
        self.s3.get_object=wrong
        with self.assertRaisesRegex(ValueError,"S3_VERSION_CHANGED"):self.collect()
    def test_substituted_digest_raw_bytes(self):
        item=self.plan["objects"][0]
        self.payloads[(item["bucket"],item["key"],item["version"])]["bytes"]=b"tampered"
        with self.assertRaisesRegex(ValueError,"S3_EXACT_OBJECT_PIN_CHANGED"):self.collect()
    def test_substituted_metadata_signature(self):
        item=self.plan["objects"][0]
        self.payloads[(item["bucket"],item["key"],item["version"])]["signature"]="0"*512
        with self.assertRaisesRegex(ValueError,"DIGEST_S3_SIGNATURE_METADATA_CHANGED"):self.collect()
    def test_plan_bundle_pin_conflict(self):
        self.plan["bundle_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"SOURCE_PIN_MISMATCH"):self.collect()
    def test_plan_location_substitution(self):
        self.plan["objects"][1]["key"]="moved/file.json.gz"
        with self.assertRaisesRegex(ValueError,"OBJECT_PATH_SUBSTITUTED"):self.collect()
    def test_saved_capture_mutated_bytes(self):
        result=self.collect()
        result["entries"][0]["raw_b64"]=base64.b64encode(b"other").decode()
        with self.assertRaisesRegex(ValueError,"SAVED_OBJECT_BYTES_CHANGED"):
            verify_saved(self.plan,self.bundle,self.evidence,result)
    def test_saved_capture_mutated_signature(self):
        result=self.collect()
        result["entries"][0]["signature_metadata"]="bad"
        with self.assertRaisesRegex(ValueError,"SAVED_DIGEST_SIGNATURE_METADATA_CHANGED"):
            verify_saved(self.plan,self.bundle,self.evidence,result)
    def test_capture_plan_mismatch(self):
        result=self.collect();result["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_PLAN_CHANGED"):
            verify_saved(self.plan,self.bundle,self.evidence,result)
    def test_saved_wrong_version(self):
        result=self.collect();result["entries"][1]["version"]="another"
        with self.assertRaisesRegex(ValueError,"SAVED_OBJECT_LOCATION_CHANGED"):
            verify_saved(self.plan,self.bundle,self.evidence,result)
    def test_account_substitution(self):
        self.plan["account_id"]="000000000000"
        with self.assertRaisesRegex(ValueError,"ACCOUNT_REGION_CHANGED"):self.collect()
    def test_validation_window_reverse(self):
        self.plan["validate_logs_end"]="2026-11-28T14:00:00Z"
        with self.assertRaisesRegex(ValueError,"VALIDATION_INTERVAL_INVALID"):self.collect()
    def test_s3_response_compressed_rejected(self):
        original=self.s3.get_object
        def wrong(**kw):
            out=original(**kw);out["ContentEncoding"]="gzip";return out
        self.s3.get_object=wrong
        with self.assertRaisesRegex(ValueError,"S3_CONTENT_ENCODING_CHANGED"):self.collect()
    def test_s3_response_length_rejected(self):
        original=self.s3.get_object
        def wrong(**kw):
            out=original(**kw);out["ContentLength"]+=1;return out
        self.s3.get_object=wrong
        with self.assertRaisesRegex(ValueError,"S3_CONTENT_LENGTH_CHANGED"):self.collect()
if __name__=="__main__":unittest.main()
