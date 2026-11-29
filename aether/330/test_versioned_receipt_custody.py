import base64,copy,datetime,io,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"329"))
from test_retained_root_highwater import RetainedRoot329
from versioned_receipt_custody import capture,verify_saved,qualify,sha,canon
UTC=datetime.timezone.utc
class STS:
    def __init__(self,account):self.account=account
    def get_caller_identity(self):
        return {"Account":self.account,"Arn":"arn:aws:sts::"+self.account+":assumed-role/custodian/test"}
class S3:
    def __init__(self,raw,version):
        self.raw=raw;self.version=version
        self.mode="COMPLIANCE";self.until=datetime.datetime(2035,1,1,tzinfo=UTC)
        self.calls=[]
    def get_object(self,**kw):
        self.calls.append(("get",kw))
        return {"VersionId":self.version,"Body":io.BytesIO(self.raw),
            "ContentLength":len(self.raw),"ResponseMetadata":{"RequestId":"mock-get-330"}}
    def get_object_retention(self,**kw):
        self.calls.append(("retention",kw))
        return {"Retention":{"Mode":self.mode,"RetainUntilDate":self.until},
            "ResponseMetadata":{"RequestId":"mock-lock-330"}}
class VersionedReceipt330(unittest.TestCase):
    def setUp(self):
        f=RetainedRoot329();f.setUp();self.f=f
        self.receipts=[f.prior]+f.receipts;self.targets=[];self.clients=[]
        for i,item in enumerate(self.receipts):
            account=("111111111111" if i%2==0 else "222222222222")
            version="retained-version-330-"+str(i)
            self.targets.append({"profile":"custodian_330_"+str(i),
                "region":"us-east-1","owner":account,
                "bucket":"external-retained-330-"+str(i),
                "key":"root/receipt-"+str(i)+".json","version":version,
                "receipt_sha256":sha(item),"receipt_length":len(canon(item)),
                "required_retention_mode":"COMPLIANCE"})
            self.clients.append((STS(account),S3(canon(item),version)))
        self.plan={"schema":"AETHER-330/plan-v1",
            "source329_plan_sha256":sha(f.plan),
            "source328_root_sha256":sha(f.f.root),
            "signed_receipts_sha256":sha(self.receipts),
            "external_baseline_sha256":f.external_pin,
            "targets":self.targets,"minimum_retention_until":"2033-01-01T00:00:00Z"}
        self.pin=sha(self.plan)
    def capture(self):
        f=self.f
        return capture(self.plan,self.pin,f.plan,f.f.root,f.prior,f.receipts,f.external_pin,self.clients)
    def saved_check(self,record=None):
        f=self.f
        return verify_saved(self.plan,self.pin,f.plan,f.f.root,f.prior,f.receipts,
                           f.external_pin,self.capture() if record is None else record)
    def full(self):
        f=self.f;g=f.f
        return qualify(self.plan,self.pin,f.plan,g.root,f.prior,f.receipts,f.external_pin,
                       self.capture(),g.pin,g.p327,g.p325,g.p326,g.bundles,g.cap,
                       g.witness,g.pub327,g.statements,g.pems)
    def test_all_three_receipts_match(self):
        self.assertTrue(self.saved_check()["receipt_versions_match"])
    def test_full_frozen_329_chain(self):
        self.assertTrue(self.full()["frozen_329_requalified"])
    def test_no_external_custody_promotion(self):
        r=self.full();self.assertFalse(r["independent_custody_verified"])
        self.assertFalse(r["physical_act_allowed"])
    def test_owner_and_version_sent(self):
        self.capture()
        for t,(_,s3) in zip(self.targets,self.clients):
            self.assertTrue(all(k["ExpectedBucketOwner"]==t["owner"] and k["VersionId"]==t["version"] for _,k in s3.calls))
    def test_wrong_sts_account(self):
        self.clients[0][0].account="999999999999"
        with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.capture()
    def test_wrong_s3_version(self):
        self.clients[0][1].version="old"
        with self.assertRaisesRegex(ValueError,"S3_VERSION_CHANGED"):self.capture()
    def test_modified_receipt_bytes(self):
        self.clients[1][1].raw=b"forged"
        with self.assertRaisesRegex(ValueError,"RECEIPT_BODY_CHANGED"):self.capture()
    def test_governance_retention_rejected(self):
        self.clients[1][1].mode="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"OBJECT_LOCK_MODE_CHANGED"):self.capture()
    def test_expired_retention_rejected(self):
        self.clients[2][1].until=datetime.datetime(2030,1,1,tzinfo=UTC)
        with self.assertRaisesRegex(ValueError,"OBJECT_LOCK_RETENTION_TOO_SHORT"):self.capture()
    def test_missing_retention_rejected(self):
        self.clients[2][1].until=None
        with self.assertRaisesRegex(ValueError,"AWS_RETENTION_TIME_NAIVE"):self.capture()
    def test_duplicate_s3_version_rejected(self):
        self.targets[1].update({"bucket":self.targets[0]["bucket"],
                                "key":self.targets[0]["key"],"version":self.targets[0]["version"]})
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"REUSED_RECEIPT_VERSION"):self.capture()
    def test_prior_baseline_rewrite(self):
        self.f.prior["root_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.capture()
    def test_saved_capture_replay(self):
        record=self.capture();record["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_PIN_CHANGED"):self.saved_check(record)
    def test_saved_receipt_body_substituted(self):
        record=self.capture();record["entries"][0]["receipt_b64"]=base64.b64encode(b"forged").decode()
        with self.assertRaisesRegex(ValueError,"CAPTURE_RECEIPT_SUBSTITUTED"):self.saved_check(record)
    def test_saved_retention_downgrade(self):
        record=self.capture();record["entries"][2]["retention_mode"]="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"CAPTURE_RETENTION_DOWNGRADED"):self.saved_check(record)
    def test_saved_version_swap(self):
        record=self.capture();record["entries"][0]["version"]="stale"
        with self.assertRaisesRegex(ValueError,"CAPTURE_RECEIPT_SUBSTITUTED"):self.saved_check(record)
if __name__=="__main__":unittest.main()
