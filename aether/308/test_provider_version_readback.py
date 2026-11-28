import base64,copy,hashlib,json,unittest
from provider_version_readback import capture,verify_two_windows,verify_reply,sha,digest,canon

class VersionedReadback(unittest.TestCase):
    def setUp(self):
        self.raw=b'{"witness":"highwater-308","seq":3}'
        self.scope={"schema":"AETHER-307/provider-scope-v1",
          "region":"us-east-1","bucket":"highwater-vault-308","key":"evidence/anchor.json",
          "version":"version-308","expected_owner":"123456789012",
          "source_head_sha256":"a"*64,"witness_head_sha256":"b"*64,"witness_seq":3,
          "highwater_raw_sha256":digest(self.raw),
          "minimum_retain_until":"2030-01-01T00:00:00Z"}
        raw_identity=b"<GetCallerIdentityResponse><Account>123456789012</Account></GetCallerIdentityResponse>"
        self.identity={"service":"sts","operation":"IDENTITY",
          "request_sha256":"c"*64,"raw_body_sha256":digest(raw_identity),
          "raw_body_b64":base64.b64encode(raw_identity).decode(),
          "metadata":{"account":"123456789012"}}
        self.config={"schema":"AETHER-308/readback-config-v1",
          "scope_sha256":sha(self.scope),"object_raw_sha256":digest(self.raw),
          "object_length":len(self.raw),"min_retention_until":"2031-01-01T00:00:00Z",
          "expected_owner":"123456789012","expected_version":"version-308",
          "expected_sts_caller_account":"123456789012","sts_identity_sha256":sha(self.identity)}
        self.headers={"x-amz-version-id":"version-308",
          "x-amz-object-lock-mode":"COMPLIANCE",
          "x-amz-object-lock-retain-until-date":"2032-01-01T00:00:00Z",
          "content-length":str(len(self.raw)),"x-amz-request-id":"mock-request-308"}
        self.requests=[]
    def mock(self,method,host,path,headers):
        self.requests.append((method,host,path,headers))
        return (200,self.headers.copy(),self.raw)
    def run_capture(self):
        return capture(self.scope,self.config,self.identity,
                       "AKIDEXAMPLE","SYNTHETICSECRET","",
                       "20261128T220000Z",self.mock)
    def frozen(self):
        result=self.run_capture()
        names={"schema","scope_sha256","source_head_sha256","expected_owner","object_version",
               "object_sha256","object_length","lock_mode","retain_until_claim",
               "aws_request_id","raw_body_b64"}
        return {k:result[k] for k in names}
    def test_exact_versioned_bytes(self):
        report=self.run_capture()
        self.assertEqual(report["object_sha256"],digest(self.raw))
        self.assertFalse(report["independent_external_custody_verified"])
    def test_get_only_and_owner_header(self):
        self.run_capture()
        method,host,path,headers=self.requests[0]
        self.assertEqual(method,"GET")
        self.assertEqual(headers["x-amz-expected-bucket-owner"],self.scope["expected_owner"])
        self.assertIn("versionId=version-308",path)
    def test_two_matching_windows(self):
        a=self.frozen();b=self.frozen()
        self.assertTrue(verify_two_windows(self.scope,self.config,self.identity,a,b)["consistent_versioned_readback"])
    def test_changed_account_identity(self):
        self.identity["metadata"]["account"]="999999999999"
        self.config["sts_identity_sha256"]=sha(self.identity)
        with self.assertRaisesRegex(ValueError,"STS_CALLER_IDENTITY_MISMATCH"):self.run_capture()
    def test_identity_digest_pin(self):
        self.config["sts_identity_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"STS_EVIDENCE_PIN_MISMATCH"):self.run_capture()
    def test_identity_raw_body_mutation(self):
        self.identity["raw_body_b64"]="AAAA"
        self.config["sts_identity_sha256"]=sha(self.identity)
        with self.assertRaisesRegex(ValueError,"STS_BODY_DIGEST_INVALID"):self.run_capture()
    def test_changed_version(self):
        self.headers["x-amz-version-id"]="new-version"
        with self.assertRaisesRegex(ValueError,"VERSION_OR_ENCODING_CHANGED"):self.run_capture()
    def test_changed_raw_highwater(self):
        self.raw=b"replacement"
        with self.assertRaisesRegex(ValueError,"VERSIONED_OBJECT_BYTES_CHANGED"):self.run_capture()
    def test_shorter_retention(self):
        self.headers["x-amz-object-lock-retain-until-date"]="2028-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"RETENTION_DEADLINE_WEAKENED"):self.run_capture()
    def test_missing_lock_headers(self):
        del self.headers["x-amz-object-lock-mode"]
        with self.assertRaisesRegex(ValueError,"OBJECT_LOCK_HEADERS_MISSING"):self.run_capture()
    def test_unpinned_bucket_owner(self):
        self.config["expected_owner"]="999999999999"
        with self.assertRaisesRegex(ValueError,"OBJECT_OWNER_OR_VERSION_CHANGED"):self.run_capture()
    def test_content_length_conflict(self):
        self.headers["content-length"]="12345"
        with self.assertRaisesRegex(ValueError,"CONTENT_LENGTH_CONFLICT"):self.run_capture()
    def test_compressed_response_rejected(self):
        self.headers["content-encoding"]="gzip"
        with self.assertRaisesRegex(ValueError,"VERSION_OR_ENCODING_CHANGED"):self.run_capture()
    def test_window_version_substitution(self):
        first=self.frozen();second=copy.deepcopy(first)
        second["object_version"]="different"
        with self.assertRaisesRegex(ValueError,"VERSION_OR_ENCODING_CHANGED"):
            verify_two_windows(self.scope,self.config,self.identity,first,second)
    def test_window_claim_retention_changed(self):
        first=self.frozen();second=copy.deepcopy(first)
        second["retain_until_claim"]="2033-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"VERSIONED_OBJECT_WINDOW_CONFLICT:retain_until_claim"):
            verify_two_windows(self.scope,self.config,self.identity,first,second)
    def test_retention_minimum_guard(self):
        self.config["min_retention_until"]="2020-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"RETENTION_BASELINE_WEAKENED"):self.run_capture()
    def test_readback_never_grants_act(self):
        result=self.run_capture()
        self.assertFalse(result["physical_act_allowed"])
        self.assertEqual(result["physical_qualification_percent"],0)

if __name__=="__main__":unittest.main()
