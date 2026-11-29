import copy,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"323"))
from test_sts_assume_role_event import AETHER323
from sts_s3_delivery_parity import qualify,verify_saved,sha,canonical
class SessionS3Parity324(unittest.TestCase):
    def setUp(self):
        f=AETHER323();f.setUp()
        self.p323=f.plan;self.r323=f.captured()
        self.p322=f.p322;self.r322=f.r322;self.p321=f.p321;self.r321=f.r321
        # The AETHER-323 fixture has no r321 field; use the source AETHER-321
        # fixture's saved record when needed (recreated from nested state).
        self.p320=f.p320;self.p319=f.p319;self.p318=f.p318;self.r318=f.r318
        self.auth=f.auth;self.anchor=f.anchor;self.h319=f.h319
        self.checks=f.checks;self.h320=f.h320
        self.events=[];self.logs=[]
        for i,(target,readback) in enumerate(zip(self.p323["targets"],self.r321["entries"])):
            eventid="s3-get-324-custodian-"+str(i)
            s3={
             "eventSource":"s3.amazonaws.com","eventName":"GetObject",
             "eventID":eventid,"eventTime":"2026-11-27T14:05:00Z",
             "userIdentity":{"type":"AssumedRole","arn":target["expected_session_arn"]},
             "requestParameters":{"bucketName":readback["bucket"],"key":readback["key"],
                                  "versionId":readback["version"]},
             "responseElements":{"x-amz-request-id":readback["get_request_id"]},
             "recipientAccountId":self.p321["capture_targets"][i]["expected_account"]}
            self.logs.append({"raw_event":json.dumps(s3,sort_keys=True,separators=(",",":")),
                              "raw_archive_sha256":chr(97+i)*64,
                              "log_ancestry_id":"owned-archive-"+str(i),
                              "event_derivation_claim":"archived_cloudtrail_s3_data_event"})
            self.events.append({"event_id":eventid,"log_file_sha256":chr(97+i)*64,
                "log_ancestry_id":"owned-archive-"+str(i),
                "expected_bucket":readback["bucket"],"expected_key":readback["key"],
                "expected_version":readback["version"],
                "expected_request_id":readback["get_request_id"]})
        self.delivery={"digest_chain_head_sha256":"c"*64,"manifest_sha256":"d"*64,
                       "custodian_root_claim":"unverified-operator-source",
                       "raw_log_archive_sha256s":[e["log_file_sha256"] for e in self.events]}
        self.plan={"schema":"AETHER-324/plan-v1",
                   "source323_plan_sha256":sha(self.p323),
                   "source323_record_sha256":sha(self.r323),
                   "source321_plan_sha256":sha(self.p321),
                   "source321_record_sha256":sha(self.r321),
                   "events":self.events,"claimed_delivery":self.delivery}
        self.pin=sha(self.plan)
        self.evidence={"schema":"AETHER-324/session-s3-evidence-v1",
                       "plan_sha256":self.pin,"s3_logs":self.logs,
                       "delivery_claim":copy.deepcopy(self.delivery)}
    def check(self):
        return verify_saved(self.plan,self.pin,self.p323,self.r323,
                            self.p321,self.r321,self.evidence)
    def full(self):
        return qualify(self.plan,self.pin,self.p323,self.r323,self.p321,self.r321,
                       self.evidence,self.p322,self.r322,self.p320,self.p319,
                       self.p318,self.r318,self.auth,self.anchor,self.h319,
                       self.checks,self.h320)
    def mutate(self,i,change):
        data=json.loads(self.logs[i]["raw_event"]);change(data)
        self.logs[i]["raw_event"]=json.dumps(data,sort_keys=True,separators=(",",":"))
    def test_matching_session_and_request(self):
        self.assertTrue(self.check()["session_and_request_parity"])
    def test_full_ancestry_hold(self):
        r=self.full();self.assertTrue(r["sts_to_s3_session_claims_correlate"])
        self.assertFalse(r["physical_act_allowed"])
    def test_digest_delivery_never_promoted(self):
        r=self.full();self.assertFalse(r["native_cloudtrail_digest_verified"])
        self.assertFalse(r["independent_delivery_custody_verified"])
    def test_wrong_s3_action(self):
        self.mutate(0,lambda x:x.update(eventName="PutObject"))
        with self.assertRaisesRegex(ValueError,"NOT_S3_GETOBJECT"):self.check()
    def test_s3_error(self):
        self.mutate(0,lambda x:x.update(errorCode="AccessDenied"))
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_FAILED"):self.check()
    def test_wrong_s3_event_id(self):
        self.mutate(0,lambda x:x.update(eventID="substituted"))
        with self.assertRaisesRegex(ValueError,"S3_EVENT_ID_CHANGED"):self.check()
    def test_wrong_sts_session(self):
        self.mutate(1,lambda x:x["userIdentity"].update(arn="forged"))
        with self.assertRaisesRegex(ValueError,"STS_TO_S3_SESSION_MISMATCH"):self.check()
    def test_non_assumed_role(self):
        self.mutate(0,lambda x:x["userIdentity"].update(type="IAMUser"))
        with self.assertRaisesRegex(ValueError,"STS_TO_S3_SESSION_MISMATCH"):self.check()
    def test_s3_precedes_sts(self):
        self.mutate(0,lambda x:x.update(eventTime="2026-11-27T13:59:00Z"))
        with self.assertRaisesRegex(ValueError,"STS_TO_S3_TIME_ORDER_OR_WINDOW_INVALID"):self.check()
    def test_s3_later_than_12_hours(self):
        self.mutate(1,lambda x:x.update(eventTime="2026-11-28T03:00:00Z"))
        with self.assertRaisesRegex(ValueError,"STS_TO_S3_TIME_ORDER_OR_WINDOW_INVALID"):self.check()
    def test_wrong_bucket(self):
        self.mutate(0,lambda x:x["requestParameters"].update(bucketName="other"))
        with self.assertRaisesRegex(ValueError,"S3_OBJECT_OR_VERSION_CHANGED"):self.check()
    def test_wrong_version(self):
        self.mutate(0,lambda x:x["requestParameters"].update(versionId="replaced"))
        with self.assertRaisesRegex(ValueError,"S3_OBJECT_OR_VERSION_CHANGED"):self.check()
    def test_wrong_request_id(self):
        self.mutate(0,lambda x:x["responseElements"].update({"x-amz-request-id":"other"}))
        with self.assertRaisesRegex(ValueError,"S3_REQUEST_ID_MISMATCH"):self.check()
    def test_wrong_recipient_account(self):
        self.mutate(0,lambda x:x.update(recipientAccountId="000000000000"))
        with self.assertRaisesRegex(ValueError,"S3_RECIPIENT_ACCOUNT_CHANGED"):self.check()
    def test_swapped_logs(self):
        self.evidence["s3_logs"]=list(reversed(self.logs))
        with self.assertRaisesRegex(ValueError,"LOG_PROVENANCE_CLAIM_CHANGED"):self.check()
    def test_delivery_manifest_substitution(self):
        self.evidence["delivery_claim"]["manifest_sha256"]="e"*64
        with self.assertRaisesRegex(ValueError,"DELIVERY_CLAIM_SUBSTITUTED"):self.check()
    def test_log_archive_pin_substitution(self):
        self.logs[0]["raw_archive_sha256"]="e"*64
        with self.assertRaisesRegex(ValueError,"LOG_PROVENANCE_CLAIM_CHANGED"):self.check()
    def test_source_sts_mutation(self):
        self.r323["entries"][0]["caller_session_arn"]="forged"
        with self.assertRaisesRegex(ValueError,"SOURCE_PIN_CHANGED:source323_record_sha256"):self.check()
    def test_source_s3_capture_mutation(self):
        self.r321["entries"][0]["get_request_id"]="changed"
        with self.assertRaisesRegex(ValueError,"SOURCE_PIN_CHANGED:source321_record_sha256"):self.check()
    def test_evidence_plan_replay(self):
        self.evidence["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"EVIDENCE_PLAN_CHANGED"):self.check()
if __name__=="__main__":unittest.main()
