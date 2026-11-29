import base64,copy,gzip,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"344"),str(ROOT/"312")]
from test_provider_anchor_readback import ProviderAnchor344
from test_cloudtrail_key_provenance import TestCloudTrail312
from signed_event_coverage import verify,sha,check_pairs,events
from cloudtrail_key_provenance import qualify as qualify312,canon
class SignedEventCoverage345(unittest.TestCase):
 def setUp(self):
    source=ProviderAnchor344();source.setUp();self.source=source
    self.saved=source.capture()
    fx=TestCloudTrail312();fx.setUp();self.fx=fx
    self.puts=[];self.gets=[];self.ids=[];self.put_requests=[]
    for i,target in enumerate(source.f.targets):
        p="put-345-"+str(i);g=self.saved["rows"][i]["request_id"]
        self.ids.append("put-event-345-"+str(i));self.put_requests.append(p)
        common={"eventSource":"s3.amazonaws.com","awsRegion":"us-east-1",
             "recipientAccountId":"111111111111"}
        self.puts.append({**common,"eventID":self.ids[-1],"eventName":"PutObject",
             "eventTime":f"2026-11-29T03:0{i}:30Z","requestID":p,
             "requestParameters":{"bucketName":target["bucket"],"key":target["key"]},
             "responseElements":{"x-amz-version-id":target["version"]}})
        self.gets.append({**common,"eventID":"get-event-345-"+str(i),
             "eventName":"GetObject","eventTime":f"2026-11-29T03:0{i}:50Z",
             "requestID":g,"requestParameters":{"bucketName":target["bucket"],
             "key":target["key"],"versionId":target["version"]}})
    self.raw=canon({"Records":fx.events["Records"]+self.puts+self.gets})
    fx.digestB["logFiles"][0]["hashValue"]=__import__("hashlib").sha256(self.raw).hexdigest()
    fx.rebuild()
    self.bundle=fx.bundle
    self.bundle["digests"]=[fx.a,fx.b]
    self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(self.raw,mtime=0)).decode()
    self.plan={"schema":"AETHER-345/log-coverage-v1",
       "source344_plan_sha256":sha(source.plan),
       "source344_readback_sha256":sha(self.saved),
       "native_bundle_sha256":sha(self.bundle),
       "object_event_ids":self.ids.copy(),
       "put_request_ids":self.put_requests.copy(),
       "max_readback_delay_seconds":120}
    self.pin=sha(self.plan)
 def check(self):
    s=self.source;f=s.f
    return verify(self.plan,self.pin,s.plan,f.plan,f.observations,f.f.plan,
       f.f.registration,f.f.f.answers,f.f.transport,s.anchor,self.saved,self.bundle)
 def resign_native_log(self):
    fx=self.fx
    self.raw=canon({"Records":fx.events["Records"]+self.puts+self.gets})
    fx.digestB["logFiles"][0]["hashValue"]=__import__("hashlib").sha256(self.raw).hexdigest()
    fx.rebuild()
    self.bundle["digests"]=[fx.a,fx.b]
    self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(self.raw,mtime=0)).decode()
    self.plan["native_bundle_sha256"]=sha(self.bundle);self.pin=sha(self.plan)
 def test_signed_six_events(self):
    result=self.check()
    self.assertTrue(result["native_rsa_log_validated"])
    self.assertEqual(result["selected_data_events_matched"],6)
 def test_hold(self):
    result=self.check()
    self.assertFalse(result["physical_act_allowed"])
    self.assertFalse(result["independent_anti_backdating_verified"])
    self.assertFalse(result["event_coverage_complete"])
 def test_rsa_source_native(self):
    self.assertTrue(qualify312(self.bundle)["cloudtrail_signature_matches_selected_key"])
 def test_bad_rsa_signature(self):
    self.bundle["digests"][1]["metadata_signature_hex"]="0"*512
    self.plan["native_bundle_sha256"]=sha(self.bundle);self.pin=sha(self.plan)
    with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):self.check()
 def test_missing_put(self):
    self.puts.pop(0);self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION"):self.check()
 def test_missing_get(self):
    self.gets.pop(2);self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION"):self.check()
 def test_wrong_put_version(self):
    self.puts[1]["responseElements"]["x-amz-version-id"]="rollback"
    self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION"):self.check()
 def test_wrong_get_version(self):
    self.gets[1]["requestParameters"]["versionId"]="rollback"
    self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION"):self.check()
 def test_wrong_account(self):
    self.puts[1]["recipientAccountId"]="999999999999"
    self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION"):self.check()
 def test_duplicate_put(self):
    self.puts.append(copy.deepcopy(self.puts[0]));self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION"):self.check()
 def test_replayed_put_event_id(self):
    self.puts[1]["eventID"]=self.puts[0]["eventID"];self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"EVENT_ID_REPLAY"):self.check()
 def test_changed_event_selector(self):
    self.plan["object_event_ids"][1]="wrong";self.pin=sha(self.plan)
    with self.assertRaisesRegex(ValueError,"PUT_EVENT_ID_CHANGED"):self.check()
 def test_event_time_reversal(self):
    self.gets[0]["eventTime"]="2026-11-29T02:59:00Z";self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_TIME_ORDER_CLAIM_INVALID"):self.check()
 def test_event_delay_excessive(self):
    self.gets[0]["eventTime"]="2026-11-29T03:15:00Z";self.resign_native_log()
    with self.assertRaisesRegex(ValueError,"SIGNED_EVENT_TIME_ORDER_CLAIM_INVALID"):self.check()
 def test_source344_readback_rewrite(self):
    self.saved["rows"][0]["version"]="replaced"
    with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source344_readback_sha256"):self.check()
 def test_source344_anchor_rewrite(self):
    self.source.anchor["sequence"]=0
    with self.assertRaisesRegex(ValueError,"ANCHOR_SIGNATURE_INVALID"):self.check()
if __name__=="__main__":unittest.main()
