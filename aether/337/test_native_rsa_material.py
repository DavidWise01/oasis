import base64,copy,gzip,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"335"),str(ROOT/"336")]
from test_cloudtrail_key_provenance import TestCloudTrail312
from test_versioned_chronology import Chronology335
from native_rsa_material import qualify,native_proof,sha,canon
from cloudtrail_key_provenance import qualify as qualify312
class NativeMaterial337(unittest.TestCase):
 def setUp(self):
  f=Chronology335();f.setUp();self.f=f
  fx=TestCloudTrail312();fx.setUp();self.fx=fx
  self.puts=[{"eventID":f"event-337-{i}",
   "eventTime":f"2026-11-28T01:0{i+1}:00Z",
   "eventSource":"s3.amazonaws.com","eventName":"PutObject",
   "recipientAccountId":"123456789012",
   "requestParameters":{"bucketName":"archive-337","key":f"challenge/obj{i}.json"}}
    for i in range(3)]
  self.raw=canon({"Records":fx.events["Records"]+self.puts})
  fx.log=gzip.compress(self.raw,mtime=0)
  fx.digestB["logFiles"][0]["hashValue"]=sha(self.raw)
  fx.rebuild()
  fx.bundle["digests"]=[fx.a,fx.b]
  fx.bundle["log_gzip_b64"]=base64.b64encode(fx.log).decode()
  self.bundle=fx.bundle
  self.archive={"schema":"AETHER-336/observed-log-v1",
    "archive_b64":base64.b64encode(self.raw).decode(),
    "archive_sha256":sha(self.raw) if False else __import__("hashlib").sha256(self.raw).hexdigest(),
    "records":copy.deepcopy(self.puts)}
  self.proof,self.native=native_proof(self.bundle,self.archive)
  self.witness=Ed25519PrivateKey.generate()
  pem=self.witness.public_key().public_bytes(serialization.Encoding.PEM,
       serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.prior={"schema":"AETHER-336/prior-v1","sequence":14,
    "challenge_id":"old-challenge-337","head_sha256":"d"*64}
  self.p336={"schema":"AETHER-336/plan-v1",
    "source335_plan_sha256":sha(f.plan),
    "source335_capture_sha256":sha(f.captured()),
    "archive_sha256":sha(self.archive),
    "rsa_proof_sha256":sha(self.proof),
    "prior_checkpoint_sha256":sha(self.prior),
    "witness_pem":pem,"witness_pem_sha256":__import__("hashlib").sha256(pem.encode()).hexdigest(),
    "challenge_id":"new-challenge-337","account":"123456789012",
    "bucket":"archive-337","keys":[f"challenge/obj{i}.json" for i in range(3)],
    "event_ids":[f"event-337-{i}" for i in range(3)],
    "max_delay_seconds":120}
  self.c335=f.captured()
  self.make_checkpoint()
  self.make_plan()
 def make_checkpoint(self):
  body={"schema":"AETHER-336/signed-checkpoint-v1",
   "challenge_id":self.p336["challenge_id"],
   "source_plan_sha256":sha(self.p336),"archive_sha256":sha(self.archive),
   "source335_capture_sha256":sha(self.c335),
   "prior_checkpoint_sha256":sha(self.prior),
   "prior_sequence":14,"sequence":15,
   "event_ids":self.p336["event_ids"].copy(),
   "event_times":[f"2026-11-28T01:0{i+1}:00Z" for i in range(3)],
   "checkpoint_time_claim":"2026-11-28T01:04:00Z"}
  self.checkpoint={**body,
    "signature_b64":base64.b64encode(self.witness.sign(canon(body))).decode()}
 def make_plan(self):
  self.plan={"schema":"AETHER-337/rsa-material-v1",
   "source335_plan_sha256":sha(self.f.plan),
   "capture335_sha256":sha(self.c335),
   "native_bundle_sha256":sha(self.bundle),
   "archive_sha256":sha(self.archive),
   "source336_plan_sha256":sha(self.p336),
   "source336_prior_sha256":sha(self.prior),
   "source336_checkpoint_sha256":sha(self.checkpoint),
   "expected_log_uncompressed_sha256":self.native["log_uncompressed_sha256"],
   "expected_rsa_chain_head_sha256":self.native["chain_head_sha256"]}
  self.pin=sha(self.plan)
 def check(self):
  f=self.f;p=f.f;q=p.f
  return qualify(self.plan,self.pin,f.plan,self.c335,self.bundle,self.archive,
    self.p336,self.prior,self.checkpoint,p.plan,q.plan,q.issue,q.f.plan,
    q.f.responses,q.f.c330,q.prior,p.registration,p.transport)
 def test_actual_native_rsa_and_all_source_gates(self):
  result=self.check()
  self.assertTrue(result["rsa_signature_verified_against_supplied_key"])
  self.assertTrue(result["exact_signed_log_archive_matched"])
  self.assertEqual(result["digests_checked"],2)
 def test_hold_and_no_independent_source(self):
  result=self.check()
  self.assertFalse(result["physical_act_allowed"])
  self.assertEqual(result["physical_qualification_percent"],0)
  self.assertFalse(result["aws_public_key_origin_independently_verified"])
 def test_frozen_312_verifies_original(self):
  self.assertTrue(qualify312(self.bundle)["cloudtrail_signature_matches_selected_key"])
 def test_rsa_signature_forged(self):
  self.bundle["digests"][1]["metadata_signature_hex"]="0"*512
  self.plan["native_bundle_sha256"]=sha(self.bundle);self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):self.check()
 def test_rsa_public_key_substituted(self):
  self.bundle["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="b"*32
  self.plan["native_bundle_sha256"]=sha(self.bundle);self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS"):self.check()
 def test_digest_chain_hash_modified(self):
  self.bundle["digests"][0]["metadata_signature_hex"]="0"*512
  self.plan["native_bundle_sha256"]=sha(self.bundle);self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):self.check()
 def test_log_gzip_bytes_changed(self):
  self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(b'{"Records":[]}',mtime=0)).decode()
  self.plan["native_bundle_sha256"]=sha(self.bundle);self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"LOG_CONTENT_HASH_MISMATCH"):self.check()
 def test_archive_byte_mismatch_even_with_signed_log(self):
  self.archive["archive_b64"]=base64.b64encode(b"not-the-signed-log").decode()
  self.archive["archive_sha256"]=__import__("hashlib").sha256(b"not-the-signed-log").hexdigest()
  with self.assertRaisesRegex(ValueError,"SIGNED_LOG_ARCHIVE_BYTES_DIVERGE"):
   native_proof(self.bundle,self.archive)
 def test_missing_log_records_rejected(self):
  self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(b'{"Records":[]}',mtime=0)).decode()
  with self.assertRaisesRegex(ValueError,"LOG_CONTENT_HASH_MISMATCH"):
   native_proof(self.bundle,self.archive)
 def test_rsa_proof_boolean_forgery_now_rejected(self):
  self.p336["rsa_proof_sha256"]="f"*64
  self.make_checkpoint();self.make_plan()
  with self.assertRaisesRegex(ValueError,"SOURCE336_RSA_CLAIM_NOT_DERIVED_FROM_NATIVE_EVIDENCE"):self.check()
 def test_frozen_335_capture_modified(self):
  self.c335["observations"][0]["version"]="stale"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:capture335_sha256"):self.check()
 def test_frozen_336_checkpoint_modified(self):
  self.checkpoint["sequence"]=14
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source336_checkpoint_sha256"):self.check()
 def test_336_wrong_event_account(self):
  self.p336["account"]="999999999999"
  self.make_checkpoint();self.make_plan()
  with self.assertRaisesRegex(ValueError,"EVENT_ACCOUNT_CHANGED"):self.check()
 def test_336_wrong_selected_event_id(self):
  self.p336["event_ids"][0]="missing-event"
  self.make_checkpoint();self.make_plan()
  with self.assertRaisesRegex(ValueError,"EVENT_MISSING_DUPLICATED_OR_ALTERED"):self.check()
 def test_source335_plan_replacement(self):
  self.f.plan["max_event_delay_seconds"]=900
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source335_plan_sha256"):self.check()
 def test_source336_checkpoint_signature_changed(self):
  self.checkpoint["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.make_plan()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check()
if __name__=="__main__":unittest.main()
