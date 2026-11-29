import base64,copy,datetime,io,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"334"))
from test_preissuance_transport import Preissuance334
from versioned_chronology import observe,verify,sha,canon
UTC=datetime.timezone.utc
class FakeSTS:
    def __init__(self,account):self.account=account
    def get_caller_identity(self):return {"Account":self.account}
class FakeS3:
    def __init__(self,raw,version,when):
        self.raw=raw;self.version=version;self.when=when;self.calls=[]
    def get_object(self,**kwargs):
        self.calls.append(kwargs)
        return {"VersionId":self.version,"ContentLength":len(self.raw),
            "Body":io.BytesIO(self.raw),"LastModified":self.when,
            "ResponseMetadata":{"RequestId":"synthetic335"}}
class Chronology335(unittest.TestCase):
    def setUp(self):
        f=Preissuance334();f.setUp();self.f=f
        original=[f.registration]+f.transport
        self.targets=[];self.clients=[]
        for i,row in enumerate(original):
            owner="111111111111" if i!=1 else "222222222222"
            version="exact-version-335-"+str(i)
            self.targets.append({"profile":"archive_335_"+str(i),
                "region":"us-east-1","owner":owner,
                "bucket":"checkpoint-335-"+str(i),"key":"challenge/object-"+str(i)+".json",
                "version":version,"bytes_sha256":sha(row),"byte_length":len(canon(row)),
                "observed_role":"registration" if i==0 else "transport-"+str(i-1)})
            self.clients.append((FakeS3(canon(row),version,datetime.datetime(
                2026,11,28,1,i+1,20,tzinfo=UTC)),FakeSTS(owner)))
        p=f.f
        self.plan={"schema":"AETHER-335/plan-v1",
            "source334_plan_sha256":sha(f.plan),
            "source333_plan_sha256":sha(p.plan),
            "source333_issuance_sha256":sha(p.issue),
            "registration_sha256":sha(f.registration),
            "transport_sha256s":[sha(x) for x in f.transport],
            "prior_highwater_sha256":sha(p.prior),
            "sources330_332_sha256":[sha(p.f.c330),sha(p.f.plan),sha(p.f.responses)],
            "targets":self.targets,"max_event_delay_seconds":120}
        self.pin=sha(self.plan)
    def captured(self):
        f=self.f;p=f.f
        return observe(self.plan,self.pin,f.plan,p.plan,p.issue,p.f.plan,
                       p.f.responses,p.f.c330,p.prior,f.registration,f.transport,self.clients)
    def checked(self,capture=None):
        f=self.f;p=f.f
        return verify(self.plan,self.pin,f.plan,p.plan,p.issue,p.f.plan,
                      p.f.responses,p.f.c330,p.prior,f.registration,f.transport,
                      self.captured() if capture is None else capture)
    def test_three_versioned_rows(self):
        r=self.checked()
        self.assertTrue(r["versioned_observation_claims_match"])
        self.assertEqual(len(r["claimed_provider_times"]),3)
    def test_holds_physical_and_time(self):
        r=self.checked()
        self.assertFalse(r["physical_act_allowed"])
        self.assertFalse(r["authenticated_provider_time_verified"])
        self.assertFalse(r["posthoc_fabrication_excluded"])
    def test_s3_selector_owner_and_version(self):
        self.captured()
        for target,(s3,_) in zip(self.targets,self.clients):
            self.assertEqual(s3.calls[0]["VersionId"],target["version"])
            self.assertEqual(s3.calls[0]["ExpectedBucketOwner"],target["owner"])
    def test_sts_wrong_account(self):
        self.clients[1][1].account="000000000000"
        with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.captured()
    def test_s3_wrong_version(self):
        self.clients[0][0].version="old"
        with self.assertRaisesRegex(ValueError,"VERSION_ID_CHANGED"):self.captured()
    def test_modified_gzip_or_json(self):
        self.clients[2][0].raw=b"tampered"
        with self.assertRaisesRegex(ValueError,"S3_OBJECT_BYTES_CHANGED"):self.captured()
    def test_duplicate_object_version(self):
        self.targets[1]["bucket"]=self.targets[0]["bucket"]
        self.targets[1]["key"]=self.targets[0]["key"]
        self.targets[1]["version"]=self.targets[0]["version"]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"S3_VERSION_SELECTOR_REUSED"):self.captured()
    def test_missing_distinct_account(self):
        self.targets[1]["owner"]=self.targets[0]["owner"]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"NO_SEPARATE_ACCOUNT_SELECTORS"):self.captured()
    def test_capture_pin_replay(self):
        row=self.captured();row["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_PLAN_CHANGED"):self.checked(row)
    def test_saved_body_substituted(self):
        row=self.captured();row["observations"][1]["body_b64"]=base64.b64encode(b"forged").decode()
        with self.assertRaisesRegex(ValueError,"SAVED_PROVIDER_OBJECT_SUBSTITUTED"):self.checked(row)
    def test_saved_version_rollback(self):
        row=self.captured();row["observations"][1]["version"]="stale"
        with self.assertRaisesRegex(ValueError,"SAVED_PROVIDER_OBJECT_SUBSTITUTED"):self.checked(row)
    def test_saved_timestamp_backward(self):
        row=self.captured();row["observations"][2]["last_modified_claim"]="2026-11-28T01:01:00Z"
        with self.assertRaisesRegex(ValueError,"PROVIDER_TIME_ORDER_CLAIM_CHANGED"):self.checked(row)
    def test_saved_timestamp_excessive_gap(self):
        row=self.captured();row["observations"][2]["last_modified_claim"]="2026-11-28T01:09:00Z"
        with self.assertRaisesRegex(ValueError,"PROVIDER_EVENT_DELAY_EXCESSIVE"):self.checked(row)
    def test_saved_timestamp_before_issuance(self):
        row=self.captured();row["observations"][0]["last_modified_claim"]="2026-11-28T00:59:00Z"
        row["observations"][1]["last_modified_claim"]="2026-11-28T00:59:50Z"
        row["observations"][2]["last_modified_claim"]="2026-11-28T01:00:40Z"
        with self.assertRaisesRegex(ValueError,"REGISTRATION_PROVIDER_TIME_OUTSIDE_ISSUE_CLAIM"):self.checked(row)
    def test_saved_timestamp_after_expiry(self):
        row=self.captured();row["observations"][1]["last_modified_claim"]="2026-11-28T01:03:00Z"
        row["observations"][2]["last_modified_claim"]="2026-11-28T01:05:00Z"
        with self.assertRaisesRegex(ValueError,"TRANSPORT_PROVIDER_TIME_OUTSIDE_EXPIRY_CLAIM"):self.checked(row)
    def test_frozen_registration_substitution(self):
        self.f.registration["sequence"]=999
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:registration_sha256"):self.captured()
    def test_frozen_admin_response_substitution(self):
        self.f.f.f.responses["signed_responses"][0]["account"]="000000000000"
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:sources330_332_sha256"):self.captured()
    def test_version_metadata_missing(self):
        self.clients[0][0].when=None
        with self.assertRaisesRegex(ValueError,"S3_LASTMODIFIED_UNTRUSTED_FORMAT"):self.captured()
if __name__=="__main__":unittest.main()
