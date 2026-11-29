import base64,copy,datetime,io,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"325")]
from test_cloudtrail_key_provenance import TestCloudTrail312
from aws_key_digest_provenance import capture,verify_saved,sha,rawsha
UTC=datetime.timezone.utc
class STS:
    def __init__(self,account):self.account=account
    def get_caller_identity(self):return {"Account":self.account}
class CloudTrail:
    def __init__(self,bundle):
        self.keys=bundle["list_public_keys"];self.next_token=None
        self.calls=[]
    def list_public_keys(self,**kwargs):
        self.calls.append(kwargs)
        result=[]
        for k in self.keys["PublicKeyList"]:
            result.append({"Fingerprint":k["Fingerprint"],
                "Value":base64.b64decode(k["Value"]),
                "ValidityStartTime":datetime.datetime.fromtimestamp(k["ValidityStartTime"],UTC),
                "ValidityEndTime":datetime.datetime.fromtimestamp(k["ValidityEndTime"],UTC)})
        return {"PublicKeyList":result,"NextToken":self.next_token}
class S3:
    def __init__(self,bundle,versions):
        self.entries=bundle["digests"];self.versions=versions
        self.override=None;self.signature_override=None;self.calls=[]
    def get_object(self,**kw):
        self.calls.append(kw)
        i=len(self.calls)-1
        raw=base64.b64decode(self.entries[i]["digest_gzip_b64"])
        if self.override is not None:raw=self.override
        return {"VersionId":self.versions[i],"Body":io.BytesIO(raw),
            "ContentLength":len(raw),
            "Metadata":{"signature":self.signature_override if self.signature_override is not None else
                        self.entries[i]["metadata_signature_hex"]},
            "ResponseMetadata":{"RequestId":"mock326"}}
class AETHER326Tests(unittest.TestCase):
    def setUp(self):
        self.bundles=[];self.targets=[];self.clients=[]
        self.source325={"schema":"AETHER-325/plan-v1","targets":[]}
        for i in range(2):
            f=TestCloudTrail312();f.setUp()
            bundle=f.bundle;self.bundles.append(bundle)
            profile="digest_profile_"+str(i)
            self.source325["targets"].append({"profile":profile})
            objs=[];versions=[]
            for j,entry in enumerate(bundle["digests"]):
                data=base64.b64decode(entry["digest_gzip_b64"])
                version="digest-version-"+str(i)+"-"+str(j)
                versions.append(version)
                objs.append({"bucket":entry["expected_s3_bucket"],
                    "key":entry["expected_s3_key"],"version":version,
                    "gzip_sha256":rawsha(data),"gzip_length":len(data),
                    "signature_hex":entry["metadata_signature_hex"]})
            self.targets.append({"profile":profile,"region":bundle["region"],
                "account":bundle["account_id"],"objects":objs,
                "expected_key_list_sha256":sha(bundle["list_public_keys"])})
            self.clients.append((CloudTrail(bundle),S3(bundle,versions),STS(bundle["account_id"])))
        self.plan={"schema":"AETHER-326/plan-v1",
                   "source325_plan_sha256":sha(self.source325),
                   "source_bundles_sha256":sha(self.bundles),
                   "targets":self.targets}
        self.pin=sha(self.plan)
    def capture(self):return capture(self.plan,self.pin,self.source325,self.bundles,self.clients)
    def verify(self):return verify_saved(self.plan,self.pin,self.source325,self.bundles,self.capture())
    def test_both_chains_signed(self):
        out=self.verify()
        self.assertTrue(out["native_rsa_signature_matches_supplied_aws_keys"])
        self.assertEqual([x["digests_checked"] for x in out["chains"]],[2,2])
    def test_same_version_and_owner_required(self):
        self.capture()
        self.assertEqual(self.clients[0][1].calls[0]["ExpectedBucketOwner"],self.targets[0]["account"])
        self.assertEqual(self.clients[0][1].calls[0]["VersionId"],self.targets[0]["objects"][0]["version"])
    def test_aws_public_key_dates_are_bounded(self):
        self.capture()
        self.assertIn("StartTime",self.clients[0][0].calls[0])
        self.assertIn("EndTime",self.clients[0][0].calls[0])
    def test_wrong_account(self):
        self.clients[0][2].account="000000000000"
        with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.capture()
    def test_key_list_substitution(self):
        self.clients[0][0].keys["PublicKeyList"][0]["Fingerprint"]="f"*32
        with self.assertRaisesRegex(ValueError,"AWS_KEY_LIST_CHANGED"):self.capture()
    def test_key_pagination_incomplete(self):
        self.clients[0][0].next_token="not-finished"
        with self.assertRaisesRegex(ValueError,"KEY_PAGINATION_INCOMPLETE"):self.capture()
    def test_digest_wrong_version(self):
        self.clients[1][1].versions[0]="different"
        with self.assertRaisesRegex(ValueError,"S3_DIGEST_VERSION_CHANGED"):self.capture()
    def test_digest_body_substituted(self):
        self.clients[0][1].override=b"forged"
        with self.assertRaisesRegex(ValueError,"S3_DIGEST_BYTES_CHANGED"):self.capture()
    def test_digest_signature_metadata_substituted(self):
        self.clients[0][1].signature_override="f"*512
        with self.assertRaisesRegex(ValueError,"DIGEST_SIGNATURE_METADATA_CHANGED"):self.capture()
    def test_frozen_source_changed(self):
        self.source325["targets"][0]["profile"]="other"
        with self.assertRaisesRegex(ValueError,"FROZEN_325_SOURCE_CHANGED"):self.capture()
    def test_profile_reuse(self):
        self.targets[1]["profile"]=self.targets[0]["profile"];self.source325["targets"][1]["profile"]=self.targets[0]["profile"]
        self.plan["source325_plan_sha256"]=sha(self.source325);self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"PROFILE_REGION_REUSED"):self.capture()
    def test_saved_chain_replaced(self):
        saved=self.capture();saved["chains"][1]["objects"][1]["raw_gzip_b64"]=base64.b64encode(b"wrong").decode()
        with self.assertRaisesRegex(ValueError,"CAPTURE_DIGEST_SUBSTITUTED"):
            verify_saved(self.plan,self.pin,self.source325,self.bundles,saved)
    def test_saved_key_response_replaced(self):
        saved=self.capture();saved["chains"][0]["public_keys"]["PublicKeyList"][0]["Fingerprint"]="f"*32
        with self.assertRaisesRegex(ValueError,"CAPTURE_KEY_OR_ACCOUNT_CHANGED"):
            verify_saved(self.plan,self.pin,self.source325,self.bundles,saved)
    def test_saved_signature_changed(self):
        saved=self.capture();saved["chains"][0]["objects"][0]["signature_hex"]="f"*512
        with self.assertRaisesRegex(ValueError,"CAPTURE_DIGEST_SUBSTITUTED"):
            verify_saved(self.plan,self.pin,self.source325,self.bundles,saved)
    def test_replayed_capture_plan(self):
        saved=self.capture();saved["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_PIN_CHANGED"):
            verify_saved(self.plan,self.pin,self.source325,self.bundles,saved)
    def test_saved_object_version_swap(self):
        saved=self.capture();saved["chains"][0]["objects"][0]["version"]="rollback"
        with self.assertRaisesRegex(ValueError,"CAPTURE_DIGEST_SUBSTITUTED"):
            verify_saved(self.plan,self.pin,self.source325,self.bundles,saved)
if __name__=="__main__":unittest.main()
