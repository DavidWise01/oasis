import base64,copy,gzip,io,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"324")]
from test_cloudtrail_key_provenance import TestCloudTrail312,zipped
from test_sts_s3_delivery_parity import SessionS3Parity324
from native_log_event_inclusion import capture,verify_capture,qualify,include,sha,canonical,rawsha
class FakeS3:
    def __init__(self,raw,version):
        self.raw=raw;self.version=version;self.calls=[]
    def get_object(self,**kwargs):
        self.calls.append(kwargs)
        return {"VersionId":self.version,"Body":io.BytesIO(self.raw),
                "ContentLength":len(self.raw),
                "ResponseMetadata":{"RequestId":"readback-325"}}
class NativeInclusion325(unittest.TestCase):
    def setUp(self):
        f=SessionS3Parity324();f.setUp()
        self.f=f;self.bundles=[];self.clients=[];self.targets=[]
        for i in range(2):
            fx=TestCloudTrail312();fx.setUp()
            event=json.loads(f.logs[i]["raw_event"])
            event["requestID"]="request-312-one"
            event["awsRegion"]="us-east-1"
            additional=copy.deepcopy(event)
            additional["eventID"]="other-request-325-"+str(i)
            additional["requestID"]="request-312-two"
            fx.events={"Records":[event,additional]}
            fx.log=zipped(canonical(fx.events))
            fx.digestB["logFiles"][0]["hashValue"]=rawsha(canonical(fx.events))
            fx.log_plan["object_bucket"]=event["requestParameters"]["bucketName"]
            fx.log_plan["object_key"]=event["requestParameters"]["key"]
            fx.log_plan["object_version"]=event["requestParameters"]["versionId"]
            fx.rebuild()
            fx.bundle["digests"]=[fx.a,fx.b]
            fx.bundle["log_plan"]=fx.log_plan
            fx.bundle["log_gzip_b64"]=base64.b64encode(fx.log).decode()
            self.bundles.append(fx.bundle)
            f.logs[i]["raw_event"]=json.dumps(event,sort_keys=True,separators=(",",":"))
            f.logs[i]["raw_archive_sha256"]=rawsha(fx.log)
            f.events[i]["log_file_sha256"]=rawsha(fx.log)
            t={"profile":"archive_325_"+str(i),"region":fx.bundle["region"],
               "owner":fx.bundle["account_id"],
               "bucket":fx.log_plan["expected_log_bucket"],
               "key":fx.log_plan["expected_log_key"],
               "version":"aws-log-version-325-"+str(i),
               "gzip_sha256":rawsha(fx.log),"gzip_length":len(fx.log),
               "event_id":f.events[i]["event_id"]}
            self.targets.append(t);self.clients.append(FakeS3(fx.log,t["version"]))
        f.delivery["raw_log_archive_sha256s"]=[t["gzip_sha256"] for t in self.targets]
        f.evidence["delivery_claim"]=copy.deepcopy(f.delivery)
        f.pin=sha(f.plan)
        f.evidence["plan_sha256"]=f.pin
        self.plan={"schema":"AETHER-325/plan-v1",
                   "source324_plan_sha256":sha(f.plan),
                   "source324_evidence_sha256":sha(f.evidence),
                   "targets":self.targets,
                   "two_bundle_sha256":[sha(x) for x in self.bundles]}
        self.pin=sha(self.plan)
    def captured(self):
        return capture(self.plan,self.pin,self.f.plan,self.f.evidence,self.bundles,self.clients)
    def check(self):
        return verify_capture(self.plan,self.pin,self.f.plan,self.f.evidence,
                              self.bundles,self.captured())
    def full(self):
        f=self.f
        return qualify(self.plan,self.pin,f.plan,f.evidence,self.bundles,self.captured(),
                       f.p323,f.r323,f.p321,f.r321,f.p322,f.r322,f.p320,f.p319,
                       f.p318,f.r318,f.auth,f.anchor,f.h319,f.checks,f.h320)
    def test_versioned_gzip_capture(self):
        self.check()
        self.assertEqual(len(self.captured()["objects"]),2)
    def test_frozen_signed_digest_and_inclusion(self):
        out=self.full()
        self.assertTrue(out["native_digest_rsa_and_chain_matched"])
        self.assertEqual(len(out["verified_event_inclusion"]),2)
    def test_no_aws_origin_promotion(self):
        self.assertFalse(self.full()["aws_key_origin_independently_authenticated"])
    def test_no_physical_act(self):
        out=self.full()
        self.assertFalse(out["physical_act_allowed"])
        self.assertEqual(out["physical_qualification_percent"],0)
    def test_owner_and_version_pinned(self):
        self.captured()
        self.assertEqual(self.clients[0].calls[0]["ExpectedBucketOwner"],self.targets[0]["owner"])
        self.assertEqual(self.clients[0].calls[0]["VersionId"],self.targets[0]["version"])
    def test_wrong_live_version(self):
        self.clients[0].version="stale"
        with self.assertRaisesRegex(ValueError,"LIVE_VERSION_CHANGED"):self.captured()
    def test_wrong_live_bytes(self):
        self.clients[1].raw=b"substituted"
        with self.assertRaisesRegex(ValueError,"LIVE_LOG_BYTES_CHANGED"):self.captured()
    def test_frozen_bundle_tamper(self):
        self.bundles[0]["list_public_keys"]["region"]="wrong"
        with self.assertRaisesRegex(ValueError,"DIGEST_BUNDLE_PIN_CHANGED"):self.captured()
    def test_archive_pin_conflict(self):
        self.f.events[0]["log_file_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"SOURCE324_PIN_CHANGED"):self.captured()
    def test_same_profile_rejected(self):
        self.targets[1]["profile"]=self.targets[0]["profile"];self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"PROFILE_REUSED"):self.captured()
    def test_capture_pin_replay(self):
        row=self.captured();row["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_PLAN_CHANGED"):
            verify_capture(self.plan,self.pin,self.f.plan,self.f.evidence,self.bundles,row)
    def test_saved_body_forgery(self):
        row=self.captured();row["objects"][0]["raw_gzip_b64"]=base64.b64encode(b"forged").decode()
        with self.assertRaisesRegex(ValueError,"CAPTURED_LOG_SUBSTITUTED"):
            verify_capture(self.plan,self.pin,self.f.plan,self.f.evidence,self.bundles,row)
    def test_saved_version_swap(self):
        row=self.captured();row["objects"][1]["version"]="wrong"
        with self.assertRaisesRegex(ValueError,"CAPTURED_LOG_SUBSTITUTED"):
            verify_capture(self.plan,self.pin,self.f.plan,self.f.evidence,self.bundles,row)
    def test_digest_key_forgery(self):
        self.bundles[0]["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="f"*32
        self.plan["two_bundle_sha256"]=[sha(x) for x in self.bundles];self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):
            self.full()
    def test_digest_signature_forgery(self):
        self.bundles[0]["digests"][-1]["metadata_signature_hex"]="0"*512
        self.plan["two_bundle_sha256"]=[sha(x) for x in self.bundles];self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):
            self.full()
    def test_digest_chain_forgery(self):
        self.bundles[0]["digests"][-1]["metadata_signature_hex"]="0"*512
        self.plan["two_bundle_sha256"]=[sha(x) for x in self.bundles];self.pin=sha(self.plan)
        with self.assertRaises(ValueError):self.full()
    def test_event_not_in_log(self):
        event=json.loads(self.f.logs[0]["raw_event"])
        event["eventID"]="missing-325"
        with self.assertRaisesRegex(ValueError,"SIGNED_LOG_EVENT_NOT_UNIQUE_OR_ABSENT"):
            include(self.bundles[0],json.dumps(event))
    def test_duplicate_event_in_log(self):
        bundle=copy.deepcopy(self.bundles[0])
        raw=gzip.decompress(base64.b64decode(bundle["log_gzip_b64"]))
        obj=json.loads(raw);obj["Records"].append(copy.deepcopy(obj["Records"][0]))
        bundle["log_gzip_b64"]=base64.b64encode(zipped(canonical(obj))).decode()
        with self.assertRaisesRegex(ValueError,"SIGNED_LOG_EVENT_NOT_UNIQUE_OR_ABSENT"):
            include(bundle,self.f.logs[0]["raw_event"])
    def test_wrong_log_location(self):
        self.targets[0]["key"]="wrong"
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"LOG_TARGET_LOCATION_CHANGED"):self.captured()
    def test_log_raw_hash_pin_altered(self):
        self.targets[0]["gzip_sha256"]="f"*64;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"FROZEN_LOG_BYTES_PIN_CHANGED"):self.captured()
if __name__=="__main__":unittest.main()
