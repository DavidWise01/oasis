import base64,copy,gzip,json,unittest
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from cloudtrail_native_integrity import (qualify,verify_digest,verify_log,
    signing_bytes,sha,unpack_gzip,validate_chain,HOLD)

def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":")).encode()
def zipped(raw):return gzip.compress(raw,mtime=0)
class CloudTrail311Tests(unittest.TestCase):
    def setUp(self):
        self.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        der=self.key.public_key().public_bytes(
            serialization.Encoding.DER,serialization.PublicFormat.PKCS1)
        self.public_key_b64=base64.b64encode(der).decode()
        self.records={"Records":[]}
        for request in ("request-311-one","request-311-two"):
            self.records["Records"].append({
                "eventSource":"s3.amazonaws.com","eventName":"GetObject",
                "awsRegion":"us-east-1","requestID":request,
                "requestParameters":{"bucketName":"archive-311","key":"head/object.json",
                                     "versionId":"object-v311"}})
        self.log_bytes=canonical(self.records)
        self.log_gzip=zipped(self.log_bytes)
        self.obj={"digestEndTime":"2026-11-28T17:00:00Z",
                  "digestS3Bucket":"logs-311",
                  "digestS3Object":"AWSLogs/123456789012/CloudTrail-Digest/us-east-1/digest311.json.gz",
                  "digestPublicKeyFingerprint":"a"*32,
                  "digestSignatureAlgorithm":"SHA256withRSA",
                  "previousDigestS3Bucket":None,"previousDigestS3Object":None,
                  "previousDigestHashValue":None,"previousDigestHashAlgorithm":None,
                  "previousDigestSignature":None,
                  "logFiles":[{"s3Bucket":"logs-311","s3Object":"AWSLogs/123456789012/CloudTrail/us-east-1/log311.json.gz",
                               "hashAlgorithm":"SHA-256","hashValue":sha(self.log_bytes)}]}
        self.plan={"schema":"AETHER-311/plan-v1","account_id":"123456789012",
                   "region":"us-east-1","digest_bucket":"logs-311",
                   "digest_key":self.obj["digestS3Object"],
                   "digest_signature_hex":"","key_fingerprint":"a"*32,
                   "public_key_der_b64":self.public_key_b64,"expected_log_bucket":"logs-311",
                   "expected_log_key":self.obj["logFiles"][0]["s3Object"],
                   "request_ids":["request-311-one","request-311-two"],
                   "object_bucket":"archive-311","object_key":"head/object.json",
                   "object_version":"object-v311"}
        self.resign()
    def resign(self):
        self.raw=canonical(self.obj)
        self.digest_gzip=zipped(self.raw)
        signature=self.key.sign(signing_bytes(self.obj,self.raw,self.obj.get("previousDigestSignature")),
                                padding.PKCS1v15(),hashes.SHA256())
        self.plan["digest_signature_hex"]=signature.hex()
    def call(self):return qualify(self.plan,self.digest_gzip,self.log_gzip)
    def test_valid_synthetic_digest_signature(self):
        result=self.call()
        self.assertTrue(result["native_digest_signature_matched"])
        self.assertFalse(result["provider_key_origin_independently_verified"])
    def test_both_getobject_ids_match(self):
        self.assertEqual(self.call()["matched_request_ids"],["request-311-one","request-311-two"])
    def test_digest_signature_corrupt(self):
        self.plan["digest_signature_hex"]="0"*512
        with self.assertRaisesRegex(ValueError,"DIGEST_RSA_SIGNATURE_INVALID"):self.call()
    def test_digest_location_substitution(self):
        self.plan["digest_key"]="moved.json.gz"
        with self.assertRaisesRegex(ValueError,"DIGEST_LOCATION_OR_FINGERPRINT_MISMATCH"):self.call()
    def test_public_key_fingerprint_conflict(self):
        self.plan["key_fingerprint"]="b"*32
        with self.assertRaisesRegex(ValueError,"DIGEST_LOCATION_OR_FINGERPRINT_MISMATCH"):self.call()
    def test_log_uncompressed_bytes_changed(self):
        self.log_gzip=zipped(b'{"Records":[]}')
        with self.assertRaisesRegex(ValueError,"LOG_CONTENT_HASH_MISMATCH"):self.call()
    def test_log_compressed_bytes_changed_but_content_same(self):
        self.log_gzip=gzip.compress(self.log_bytes,compresslevel=1,mtime=0)
        self.assertEqual(self.call()["record_count"],2)
    def test_missing_data_event(self):
        self.records["Records"].pop();self.log_bytes=canonical(self.records)
        self.obj["logFiles"][0]["hashValue"]=sha(self.log_bytes)
        self.log_gzip=zipped(self.log_bytes);self.resign()
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_DATA_EVENTS_MISSING_OR_UNMATCHED"):self.call()
    def test_wrong_object_version(self):
        self.records["Records"][0]["requestParameters"]["versionId"]="wrong"
        self.log_bytes=canonical(self.records)
        self.obj["logFiles"][0]["hashValue"]=sha(self.log_bytes)
        self.log_gzip=zipped(self.log_bytes);self.resign()
        with self.assertRaisesRegex(ValueError,"S3_GETOBJECT_DATA_EVENTS_MISSING_OR_UNMATCHED"):self.call()
    def test_wrong_bucket(self):
        self.plan["expected_log_bucket"]="wrong-bucket"
        with self.assertRaisesRegex(ValueError,"LOG_LOCATION_NOT_UNIQUE"):self.call()
    def test_log_algorithm_downgrade(self):
        self.obj["logFiles"][0]["hashAlgorithm"]="MD5";self.resign()
        with self.assertRaisesRegex(ValueError,"LOG_HASH_ALGORITHM_INVALID"):self.call()
    def test_rsa_public_key_replaced(self):
        other=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        der=other.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.PKCS1)
        self.plan["public_key_der_b64"]=base64.b64encode(der).decode()
        with self.assertRaisesRegex(ValueError,"DIGEST_RSA_SIGNATURE_INVALID"):self.call()
    def test_gzip_trailing_bytes_rejected(self):
        self.digest_gzip+=b"trailing"
        with self.assertRaisesRegex(ValueError,"GZIP_UNBOUNDED_OR_TRAILING"):self.call()
    def test_overcompressed_expansion_rejected(self):
        with self.assertRaisesRegex(ValueError,"GZIP_UNBOUNDED_OR_TRAILING|GZIP_EXPANDED_LIMIT"):
            unpack_gzip(zipped(b"x"*(8*1024*1024+1)))
    def test_previous_link_absent_is_not_asserted(self):
        self.assertFalse(self.call()["previous_digest_chain_matched"])
    def test_previous_digest_hash_changed(self):
        previous={"digestEndTime":"2026-11-28T16:00:00Z","digestS3Bucket":"logs-311",
                  "digestS3Object":"previous.json.gz","digestPublicKeyFingerprint":"a"*32,
                  "digestSignatureAlgorithm":"SHA256withRSA",
                  "previousDigestSignature":None,"logFiles":[]}
        raw=canonical(previous)
        signature=self.key.sign(signing_bytes(previous,raw,None),padding.PKCS1v15(),hashes.SHA256())
        self.obj.update({"previousDigestS3Bucket":"logs-311","previousDigestS3Object":"previous.json.gz",
                         "previousDigestHashValue":sha(raw),"previousDigestHashAlgorithm":"SHA-256",
                         "previousDigestSignature":signature.hex()})
        self.resign()
        result=qualify(self.plan,self.digest_gzip,self.log_gzip,zipped(raw),self.public_key_b64)
        self.assertTrue(result["previous_digest_chain_matched"])
        with self.assertRaisesRegex(ValueError,"PREVIOUS_DIGEST_HASH_OR_LOCATION_MISMATCH"):
            qualify(self.plan,self.digest_gzip,self.log_gzip,zipped(raw+b" "),self.public_key_b64)
    def test_no_physical_act(self):
        result=self.call();self.assertFalse(result["physical_act_allowed"])
        self.assertEqual(result["physical_qualification_percent"],0)

if __name__=="__main__":unittest.main()
