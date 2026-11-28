import base64,copy,gzip,json,unittest
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from cloudtrail_key_provenance import qualify,canon,signing_bytes,sha
def zipped(v):return gzip.compress(v,mtime=0)
class TestCloudTrail312(unittest.TestCase):
    def setUp(self):
        self.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        der=self.key.public_key().public_bytes(serialization.Encoding.DER,
                             serialization.PublicFormat.PKCS1)
        self.pem64=base64.b64encode(der).decode()
        self.fp="a"*32
        self.events={"Records":[{"eventSource":"s3.amazonaws.com","eventName":"GetObject",
              "awsRegion":"us-east-1","requestID":request,
              "requestParameters":{"bucketName":"archive-312","key":"highwater/version.json",
                "versionId":"v312"}} for request in ("request-312-one","request-312-two")]}
        self.log=zipped(canon(self.events))
        self.digestA={"awsAccountId":"123456789012","digestEndTime":"2026-11-28T16:00:00Z",
            "digestS3Bucket":"audit-312","digestS3Object":"CloudTrail-Digest/digest-A.json.gz",
            "digestPublicKeyFingerprint":self.fp,"digestSignatureAlgorithm":"SHA256withRSA",
            "previousDigestS3Bucket":None,"previousDigestS3Object":None,
            "previousDigestHashAlgorithm":None,"previousDigestHashValue":None,
            "previousDigestSignature":None,"logFiles":[]}
        self.digestB=copy.deepcopy(self.digestA)
        self.digestB["digestEndTime"]="2026-11-28T17:00:00Z"
        self.digestB["digestS3Object"]="CloudTrail-Digest/digest-B.json.gz"
        self.digestB["logFiles"]=[{"s3Bucket":"audit-312",
            "s3Object":"CloudTrail/log-B.json.gz","hashAlgorithm":"SHA-256",
            "hashValue":sha(canon(self.events))}]
        self.log_plan={"account_id":"123456789012","region":"us-east-1",
            "expected_log_bucket":"audit-312","expected_log_key":"CloudTrail/log-B.json.gz",
            "request_ids":["request-312-one","request-312-two"],
            "object_bucket":"archive-312","object_key":"highwater/version.json","object_version":"v312"}
        self.rebuild()
        self.bundle={"schema":"AETHER-312/qualification-v1","region":"us-east-1",
           "account_id":"123456789012",
           "list_public_keys":{"region":"us-east-1","NextToken":None,"PublicKeyList":[{
               "Fingerprint":self.fp,"Value":self.pem64,
               "ValidityStartTime":1790000000.0,"ValidityEndTime":1830000000.0}]},
           "digests":[self.a,self.b],"log_plan":self.log_plan,
           "log_gzip_b64":base64.b64encode(self.log).decode()}
    def signed(self,obj):
        raw=canon(obj)
        signature=self.key.sign(signing_bytes(obj,raw,obj.get("previousDigestSignature")),
                               padding.PKCS1v15(),hashes.SHA256())
        return {"digest_gzip_b64":base64.b64encode(zipped(raw)).decode(),
                "metadata_signature_hex":signature.hex(),
                "expected_s3_bucket":obj["digestS3Bucket"],
                "expected_s3_key":obj["digestS3Object"]}
    def rebuild(self):
        self.a=self.signed(self.digestA)
        self.digestB["previousDigestS3Bucket"]=self.digestA["digestS3Bucket"]
        self.digestB["previousDigestS3Object"]=self.digestA["digestS3Object"]
        self.digestB["previousDigestHashAlgorithm"]="SHA-256"
        self.digestB["previousDigestHashValue"]=sha(canon(self.digestA))
        self.digestB["previousDigestSignature"]=self.a["metadata_signature_hex"]
        self.b=self.signed(self.digestB)
    def check(self):return qualify(self.bundle)
    def test_two_valid_digests_match(self):
        r=self.check();self.assertEqual(r["digests_checked"],2)
        self.assertTrue(r["cloudtrail_signature_matches_selected_key"])
    def test_no_authority_promotion(self):
        r=self.check();self.assertEqual(r["physical_qualification_percent"],0)
        self.assertFalse(r["aws_key_origin_authenticated"])
    def test_region_substitution(self):
        self.bundle["list_public_keys"]["region"]="us-west-2"
        with self.assertRaisesRegex(ValueError,"REGION_MISMATCH"):self.check()
    def test_expired_key(self):
        self.bundle["list_public_keys"]["PublicKeyList"][0]["ValidityEndTime"]=1790000001
        with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):self.check()
    def test_not_yet_valid_key(self):
        self.bundle["list_public_keys"]["PublicKeyList"][0]["ValidityStartTime"]=1820000000
        with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):self.check()
    def test_wrong_fingerprint(self):
        self.bundle["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="b"*32
        with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):self.check()
    def test_overlapping_duplicate_fingerprint(self):
        self.bundle["list_public_keys"]["PublicKeyList"].append(
             copy.deepcopy(self.bundle["list_public_keys"]["PublicKeyList"][0]))
        with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):self.check()
    def test_incomplete_key_pagination(self):
        self.bundle["list_public_keys"]["NextToken"]="not-fetched"
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_PAGINATION"):self.check()
    def test_key_bytes_replaced(self):
        alternative=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        der=alternative.public_key().public_bytes(serialization.Encoding.DER,
                             serialization.PublicFormat.PKCS1)
        self.bundle["list_public_keys"]["PublicKeyList"][0]["Value"]=base64.b64encode(der).decode()
        with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):self.check()
    def test_digest_signature_mutated(self):
        self.bundle["digests"][1]["metadata_signature_hex"]="0"*512
        with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):self.check()
    def test_chain_hash_changed(self):
        self.digestB["previousDigestHashValue"]="f"*64
        self.b=self.signed(self.digestB);self.bundle["digests"][1]=self.b
        with self.assertRaisesRegex(ValueError,"PREVIOUS_DIGEST_CHAIN_BROKEN"):self.check()
    def test_chain_signature_changed(self):
        self.digestB["previousDigestSignature"]="0"*512
        self.b=self.signed(self.digestB);self.bundle["digests"][1]=self.b
        with self.assertRaisesRegex(ValueError,"PREVIOUS_DIGEST_SIGNATURE_LINK_INVALID"):self.check()
    def test_digest_time_backward(self):
        self.digestB["digestEndTime"]="2026-11-28T15:00:00Z"
        self.b=self.signed(self.digestB);self.bundle["digests"][1]=self.b
        with self.assertRaisesRegex(ValueError,"DIGEST_TIME_NOT_INCREASING"):self.check()
    def test_digest_account_changed(self):
        self.digestB["awsAccountId"]="999999999999"
        self.b=self.signed(self.digestB);self.bundle["digests"][1]=self.b
        with self.assertRaisesRegex(ValueError,"DIGEST_ACCOUNT_ID_CHANGED"):self.check()
    def test_wrong_object_version(self):
        self.bundle["log_plan"]["object_version"]="wrong-version"
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_DATA_EVENTS_MISSING_OR_UNMATCHED"):self.check()
    def test_log_tamper(self):
        self.bundle["log_gzip_b64"]=base64.b64encode(zipped(b'{"Records":[]}')).decode()
        with self.assertRaisesRegex(ValueError,"LOG_CONTENT_HASH_MISMATCH"):self.check()
    def test_digest_file_location_swap(self):
        self.bundle["digests"][1]["expected_s3_key"]="another-digest.json.gz"
        with self.assertRaisesRegex(ValueError,"DIGEST_LOCATION_DIVERGENCE|EXPECTED_DIGEST_LOCATION_CHANGED"):self.check()
    def test_both_fingerprint_spellings_consistent(self):
        self.digestB["publicKeyFingerprint"]=self.fp
        self.b=self.signed(self.digestB);self.bundle["digests"][1]=self.b
        self.assertEqual(self.check()["digests_checked"],2)
    def test_conflicting_fingerprint_spellings(self):
        self.digestB["publicKeyFingerprint"]="b"*32
        self.b=self.signed(self.digestB);self.bundle["digests"][1]=self.b
        with self.assertRaisesRegex(ValueError,"DIGEST_FINGERPRINT_AMBIGUOUS"):self.check()
if __name__=="__main__":unittest.main()
