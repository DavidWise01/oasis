import base64,copy,datetime,io,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"320"))
from test_two_custodian_authorization import TwoCustodians320
from cross_account_checkpoint_readback import capture,verify_saved,qualify,sha,canonical,hash_bytes
UTC=datetime.timezone.utc
class MockSTS:
    def __init__(self,account,role):
        self.account=account;self.role=role
    def get_caller_identity(self):
        return {"Account":self.account,
                "Arn":"arn:aws:sts::"+self.account+":assumed-role/"+self.role+"/session-321"}
class MockS3:
    def __init__(self,blob,version):
        self.blob=blob;self.version=version;self.mode="COMPLIANCE"
        self.until=datetime.datetime(2034,1,1,tzinfo=UTC)
        self.owner_requests=[]
    def get_object(self,**kw):
        self.owner_requests.append(kw)
        return {"VersionId":self.version,"Body":io.BytesIO(self.blob),
                "ContentLength":len(self.blob),"ResponseMetadata":{"RequestId":"mock-321"}}
    def get_object_retention(self,**kw):
        self.owner_requests.append(kw)
        return {"Retention":{"Mode":self.mode,"RetainUntilDate":self.until}}
class CrossAccount321(unittest.TestCase):
    def setUp(self):
        fx=TwoCustodians320();fx.setUp()
        self.p320=fx.plan;self.p319=fx.p319;self.p318=fx.p318;self.r318=fx.r318
        self.auth=fx.authorization;self.anchor=fx.anchor;self.hist319=fx.old_history
        self.checkpoints=fx.checkpoints;self.hist320=fx.history
        self.targets=[];self.clients=[]
        for i,row in enumerate(self.checkpoints):
            raw=canonical(row);role="external-a" if i==0 else "external-b"
            account=self.p320["custodian_accounts"][i]
            t={"aws_profile":"archive_"+str(i),"region":"us-east-1",
               "expected_account":account,
               "expected_principal_arn":self.p320["custodian_keys"][i]["principal_arn"],
               "bucket":"external-archive-"+str(i)+"-321","key":"highwater/checkpoint.json",
               "version":"source-version-321-"+str(i),
               "expected_raw_sha256":hash_bytes(raw),"expected_length":len(raw),
               "minimum_retention_until":"2030-01-01T00:00:00Z"}
            self.targets.append(t)
            self.clients.append((MockSTS(account,role),MockS3(raw,t["version"])))
        self.plan={"schema":"AETHER-321/plan-v1","source320_sha256":sha(self.p320),
                   "source_checkpoints_sha256":sha(self.checkpoints),
                   "capture_targets":self.targets,"controller_profiles_distinct":True}
        self.pin=sha(self.plan)
    def captured(self):return capture(self.plan,self.pin,self.p320,self.checkpoints,self.clients)
    def checked(self):
        return qualify(self.plan,self.pin,self.p320,self.p319,self.p318,self.r318,
                       self.auth,self.anchor,self.hist319,self.checkpoints,self.hist320,self.captured())
    def test_two_versioned_receipts_match(self):
        self.assertTrue(verify_saved(self.plan,self.pin,self.p320,self.checkpoints,self.captured())["two_versioned_objects_match"])
    def test_full_frozen_chain_qualifies(self):
        self.assertTrue(self.checked()["source320_two_signatures_matched"])
    def test_hard_hold(self):
        result=self.checked()
        self.assertFalse(result["physical_act_allowed"])
        self.assertFalse(result["authenticated_independent_administration"])
    def test_expected_bucket_owner_sent(self):
        self.captured()
        for t,(_,s3) in zip(self.targets,self.clients):
            self.assertTrue(all(x["ExpectedBucketOwner"]==t["expected_account"] for x in s3.owner_requests))
    def test_version_id_sent(self):
        self.captured()
        for t,(_,s3) in zip(self.targets,self.clients):
            self.assertTrue(all(x["VersionId"]==t["version"] for x in s3.owner_requests))
    def test_distinct_profiles_required(self):
        self.targets[1]["aws_profile"]=self.targets[0]["aws_profile"];self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"PROFILE_REUSED_OR_INVALID"):self.captured()
    def test_changed_aws_account(self):
        self.clients[0][0].account="000000000000"
        with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_OR_PRINCIPAL_CHANGED"):self.captured()
    def test_changed_role(self):
        self.clients[1][0].role="unauthorized-role"
        with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_OR_PRINCIPAL_CHANGED"):self.captured()
    def test_changed_version(self):
        self.clients[0][1].version="stale-version"
        with self.assertRaisesRegex(ValueError,"S3_VERSION_CHANGED"):self.captured()
    def test_changed_remote_bytes(self):
        self.clients[1][1].blob=b"forged-body"
        with self.assertRaisesRegex(ValueError,"S3_OBJECT_BYTES_CHANGED"):self.captured()
    def test_degraded_object_lock(self):
        self.clients[1][1].mode="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"RETENTION_NOT_COMPLIANCE"):self.captured()
    def test_expired_retention(self):
        self.clients[1][1].until=datetime.datetime(2029,1,1,tzinfo=UTC)
        with self.assertRaisesRegex(ValueError,"RETENTION_TOO_SHORT"):self.captured()
    def test_changed_source_plan(self):
        self.p320["expected_head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.captured()
    def test_saved_body_substitution(self):
        record=self.captured();record["entries"][0]["raw_b64"]=base64.b64encode(b"forged").decode()
        with self.assertRaisesRegex(ValueError,"SAVED_CHECKPOINT_BYTES_CHANGED"):
            verify_saved(self.plan,self.pin,self.p320,self.checkpoints,record)
    def test_saved_principal_substitution(self):
        record=self.captured();record["entries"][0]["principal_arn"]="arn:aws:sts::111111111111:assumed-role/forged/session"
        with self.assertRaisesRegex(ValueError,"SAVED_PRINCIPAL_ROLE_CHANGED"):
            verify_saved(self.plan,self.pin,self.p320,self.checkpoints,record)
    def test_saved_retention_downgrade(self):
        record=self.captured();record["entries"][0]["retention_mode"]="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"SAVED_RETENTION_WEAKENED"):
            verify_saved(self.plan,self.pin,self.p320,self.checkpoints,record)
    def test_mutated_frozen_checkpoint_signature(self):
        self.checkpoints[0]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.captured()
    def test_saved_version_substitution(self):
        record=self.captured();record["entries"][0]["version"]="replacement"
        with self.assertRaisesRegex(ValueError,"SAVED_IDENTITY_OR_OBJECT_CHANGED:version"):
            verify_saved(self.plan,self.pin,self.p320,self.checkpoints,record)
    def test_request_id_is_diagnostic_only(self):
        result=self.checked()
        self.assertFalse(result["provider_account_control_proven"])
    def test_replayed_capture_plan_pin(self):
        record=self.captured();record["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_SOURCE_CHANGED"):
            verify_saved(self.plan,self.pin,self.p320,self.checkpoints,record)
if __name__=="__main__":unittest.main()
