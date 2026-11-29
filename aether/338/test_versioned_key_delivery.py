import base64,copy,datetime,io,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"337")]
from test_cloudtrail_key_provenance import TestCloudTrail312
from native_rsa_material import native_proof
from versioned_key_delivery import capture,verify_saved,sha,rawhash,decode
UTC=datetime.timezone.utc
class STS:
 def __init__(self,a):self.account=a
 def get_caller_identity(self):return {"Account":self.account,"Arn":"arn:aws:sts::"+self.account+":assumed-role/readonly/session"}
class CT:
 def __init__(self,records):self.records=records;self.token=None;self.requests=[]
 def list_public_keys(self,**kw):
  self.requests.append(kw)
  return {"PublicKeyList":self.records,"NextToken":self.token}
class S3:
 def __init__(self,objects):self.objects=objects;self.calls=[]
 def get_object(self,**kw):
  self.calls.append(kw)
  path=(kw["Bucket"],kw["Key"],kw["VersionId"])
  if path not in self.objects:raise ValueError("UNKNOWN_OBJECT_SELECTOR")
  obj=self.objects[path]
  return {"VersionId":obj["version"],"Body":io.BytesIO(obj["raw"]),
    "ContentLength":len(obj["raw"]),"Metadata":obj["metadata"],
    "ResponseMetadata":{"RequestId":"synthetic-338"}}
class NativeReadback338(unittest.TestCase):
 def setUp(self):
  fx=TestCloudTrail312();fx.setUp();self.fx=fx
  self.bundle=copy.deepcopy(fx.bundle)
  original=fx.log
  raw=__import__("gzip").decompress(original)
  self.archive={"schema":"AETHER-336/observed-log-v1",
    "archive_b64":base64.b64encode(raw).decode(),
    "archive_sha256":rawhash(raw),"records":[]}
  proof,native=native_proof(self.bundle,self.archive)
  self.p337={"native_bundle_sha256":sha(self.bundle),
     "archive_sha256":sha(self.archive),
     "expected_log_uncompressed_sha256":native["log_uncompressed_sha256"],
     "expected_rsa_chain_head_sha256":native["chain_head_sha256"]}
  self.objects={};targets=[]
  for i,d in enumerate(self.bundle["digests"]):
   raw=decode(d["digest_gzip_b64"]);version="digest-version-"+str(i)
   t={"role":"digest-"+str(i),"bucket":d["expected_s3_bucket"],
    "key":d["expected_s3_key"],"version":version,"gzip_sha256":rawhash(raw),
    "gzip_length":len(raw),"signature_hex":d["metadata_signature_hex"]}
   targets.append(t)
   self.objects[(t["bucket"],t["key"],version)]={"raw":raw,"version":version,
     "metadata":{"signature":d["metadata_signature_hex"]}}
  raw=decode(self.bundle["log_gzip_b64"])
  t={"role":"log","bucket":self.bundle["log_plan"]["expected_log_bucket"],
      "key":self.bundle["log_plan"]["expected_log_key"],"version":"log-version",
      "gzip_sha256":rawhash(raw),"gzip_length":len(raw),"signature_hex":None}
  targets.append(t)
  self.objects[(t["bucket"],t["key"],t["version"])]={"raw":raw,
       "version":t["version"],"metadata":{}}
  self.plan={"schema":"AETHER-338/plan-v1","source337_plan_sha256":sha(self.p337),
     "bundle_sha256":sha(self.bundle),"archive_sha256":sha(self.archive),
     "profile":"synthetic_338","region":self.bundle["region"],"account":self.bundle["account_id"],
     "key_list_sha256":sha(self.bundle["list_public_keys"]),"objects":targets}
  self.pin=sha(self.plan)
  row=self.bundle["list_public_keys"]["PublicKeyList"][0]
  self.ct=CT([{"Fingerprint":row["Fingerprint"],"Value":decode(row["Value"]),
   "ValidityStartTime":datetime.datetime.fromtimestamp(row["ValidityStartTime"],UTC),
   "ValidityEndTime":datetime.datetime.fromtimestamp(row["ValidityEndTime"],UTC)}])
  self.sts=STS(self.bundle["account_id"]);self.s3=S3(self.objects)
 def captured(self):
  return capture(self.plan,self.pin,self.bundle,self.archive,self.p337,self.sts,self.ct,self.s3)
 def verified(self,record=None):
  return verify_saved(self.plan,self.pin,self.bundle,self.archive,self.p337,
         self.captured() if record is None else record)
 def test_native_proof_and_exact_three_versions(self):
  result=self.verified()
  self.assertTrue(result["native_rsa_reverified"])
  self.assertTrue(result["signed_log_version_matches"])
  self.assertTrue(result["signed_digest_versions_match"])
 def test_hold_remains(self):
  r=self.verified()
  self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["aws_public_key_origin_independently_authenticated"])
 def test_exact_s3_version_and_owner(self):
  self.captured()
  for target,request in zip(self.plan["objects"],self.s3.calls):
   self.assertEqual((request["Bucket"],request["Key"],request["VersionId"]),
                    (target["bucket"],target["key"],target["version"]))
   self.assertEqual(request["ExpectedBucketOwner"],self.plan["account"])
 def test_cloudtrail_window_requested(self):
  self.captured();self.assertEqual(len(self.ct.requests),1)
  self.assertTrue(self.ct.requests[0]["StartTime"]<=self.ct.requests[0]["EndTime"])
 def test_pagination_rejected(self):
  self.ct.token="unfetched-page"
  with self.assertRaisesRegex(ValueError,"KEY_PAGINATION_INCOMPLETE"):self.captured()
 def test_key_rotation_or_material_change(self):
  self.ct.records[0]["Fingerprint"]="f"*32
  with self.assertRaisesRegex(ValueError,"AWS_KEY_MATERIAL_OR_ROTATION_CHANGED"):self.captured()
 def test_key_material_substitution(self):
  self.ct.records[0]["Value"]=b"forged"
  with self.assertRaisesRegex(ValueError,"PUBLIC_KEY_DER_INVALID|AWS_KEY_MATERIAL_OR_ROTATION_CHANGED"):self.captured()
 def test_wrong_sts_account(self):
  self.sts.account="999999999999"
  with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.captured()
 def test_wrong_s3_version(self):
  self.objects[(self.plan["objects"][0]["bucket"],self.plan["objects"][0]["key"],
     self.plan["objects"][0]["version"])]["version"]="stale"
  with self.assertRaisesRegex(ValueError,"S3_VERSION_CHANGED"):self.captured()
 def test_digest_bytes_substitution(self):
  obj=self.plan["objects"][0]
  self.objects[(obj["bucket"],obj["key"],obj["version"])]["raw"]=b"forged"
  with self.assertRaisesRegex(ValueError,"S3_OBJECT_BYTES_OR_LENGTH_CHANGED"):self.captured()
 def test_log_bytes_substitution(self):
  obj=self.plan["objects"][-1]
  self.objects[(obj["bucket"],obj["key"],obj["version"])]["raw"]=b"forged"
  with self.assertRaisesRegex(ValueError,"S3_OBJECT_BYTES_OR_LENGTH_CHANGED"):self.captured()
 def test_digest_metadata_changed(self):
  obj=self.plan["objects"][1]
  self.objects[(obj["bucket"],obj["key"],obj["version"])]["metadata"]={"signature":"0"*512}
  with self.assertRaisesRegex(ValueError,"DIGEST_SIGNATURE_METADATA_CHANGED"):self.captured()
 def test_saved_public_key_substituted(self):
  row=self.captured();row["public_keys"]["PublicKeyList"][0]["Fingerprint"]="f"*32
  with self.assertRaisesRegex(ValueError,"CAPTURE_KEY_MATERIAL_CHANGED"):self.verified(row)
 def test_saved_digest_version_substituted(self):
  row=self.captured();row["objects"][0]["version"]="old"
  with self.assertRaisesRegex(ValueError,"CAPTURE_OBJECT_SUBSTITUTED"):self.verified(row)
 def test_saved_log_body_changed(self):
  row=self.captured();row["objects"][-1]["body_b64"]=base64.b64encode(b"forged").decode()
  with self.assertRaisesRegex(ValueError,"CAPTURE_OBJECT_SUBSTITUTED"):self.verified(row)
 def test_frozen_bundle_changed(self):
  self.bundle["digests"][0]["metadata_signature_hex"]="0"*512
  with self.assertRaisesRegex(ValueError,"FROZEN_337_SOURCE_CHANGED"):self.verified()
 def test_wrong_337_chain_head(self):
  self.p337["expected_rsa_chain_head_sha256"]="f"*64
  self.plan["source337_plan_sha256"]=sha(self.p337);self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"FROZEN_337_RSA_RESULT_CHANGED"):self.verified()
 def test_duplicate_digest_version(self):
  self.plan["objects"][1]["key"]=self.plan["objects"][0]["key"]
  self.plan["objects"][1]["version"]=self.plan["objects"][0]["version"]
  self.plan["objects"][1]["bucket"]=self.plan["objects"][0]["bucket"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"OBJECT_SOURCE_BINDING_CHANGED"):self.captured()
if __name__=="__main__":unittest.main()
