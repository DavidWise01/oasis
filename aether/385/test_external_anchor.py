import base64,copy,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from external_anchor import verify,assess,canon,sha,phase384

def sign(key,ck):
 ck["signature_b64"]=base64.b64encode(key.sign(canon(
  {k:v for k,v in ck.items() if k!="signature_b64"}))).decode()
class ExternalAnchor385(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  self.leaves=[f"{i+1:064x}" for i in range(4)]
  self.old={"schema":"AETHER-384/signed-root-v1","log_id":"synthetic-log","tree_size":2,
   "root_sha256":phase384.c367.root(self.leaves[:2]).hex(),
   "issued_utc_claim":"2026-11-10T00:00:00Z"}
  self.new={"schema":"AETHER-384/signed-root-v1","log_id":"synthetic-log","tree_size":4,
   "root_sha256":phase384.c367.root(self.leaves).hex(),
   "issued_utc_claim":"2026-11-15T00:00:00Z"}
  self.resign()
  pem=self.pem()
  self.trust={"schema":"AETHER-384/consistency-trust-v1",
   "log_id":"synthetic-log","public_key_pem":pem,"key_sha256":sha(pem.encode()),
   "old_checkpoint_sha256":sha(canon(self.old)),"maximum_size":64}
  self.anchor={"schema":"AETHER-385/historical-record-v1","log_id":"synthetic-log",
    "old_checkpoint_sha256":sha(canon(self.old)),
    "log_key_sha256":sha(pem.encode()),"public_record_id":"synthetic-record-001",
    "published_utc_claim":"2026-11-10T01:00:00Z"}
  self.envelope={"schema":"AETHER-385/external-anchor-v1",
   "archive_capture":{},"trust":self.trust,"trust_pin":sha(canon(self.trust)),
   "old":self.old,"new":self.new,
   "consistency_proof":phase384.c367.consistency_proof(self.leaves,2),
   "challenge_utc_claim":"2026-11-20T00:00:00Z"}
  self.pack()
 def pem(self):
  return self.key.public_key().public_bytes(
   serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
 def resign(self):
  sign(self.key,self.old);sign(self.key,self.new)
 def pack(self):
  raw=canon(self.anchor);self.fixed=sha(raw)
  self.envelope["archive_capture"]={"schema":"AETHER-385/raw-capture-v1",
   "source_url":"https://archive.example.org/record/001",
   "archive_record_id":"synthetic-record-001",
   "raw_base64":base64.b64encode(raw).decode(),"raw_sha256":sha(raw),
   "observed_utc_claim":"2026-11-17T00:00:00Z","transport_claim":"OFFLINE_EXPORT"}
 def check(self):return verify(self.envelope,self.fixed)
 def reject(self,pattern):
  with self.assertRaisesRegex(ValueError,pattern):self.check()
 def test_consistent_still_hold(self):
  r=self.check()
  self.assertTrue(r["signed_succession_consistent"])
  self.assertFalse(r["independent_custody_verified"])
 def test_missing_envelope_field(self):
  self.envelope.pop("consistency_proof");self.reject("ENVELOPE_SCHEMA")
 def test_bad_pin(self):self.fixed="f"*64;self.reject("EXTERNAL_ANCHOR_PIN_CHANGED")
 def test_changed_capture(self):
  self.envelope["archive_capture"]["raw_base64"]=base64.b64encode(b"altered").decode()
  self.reject("EXTERNAL_ANCHOR_PIN_CHANGED")
 def test_tampered_capture_digest(self):
  self.envelope["archive_capture"]["raw_sha256"]="f"*64
  self.reject("EXTERNAL_ANCHOR_PIN_CHANGED")
 def test_http_url_denied(self):
  self.envelope["archive_capture"]["source_url"]="http://archive.example.org/record"
  self.reject("SOURCE_URL")
 def test_credentials_denied(self):
  self.envelope["archive_capture"]["source_url"]="https://u:p@archive.example.org/record"
  self.reject("SOURCE_URL")
 def test_duplicate_record_identity(self):
  self.envelope["archive_capture"]["archive_record_id"]="forged-record"
  self.reject("RECORD_ID_CONFLICT")
 def test_unrecognized_transport(self):
  self.envelope["archive_capture"]["transport_claim"]="VERIFIED"
  self.reject("TRANSPORT_CLAIM")
 def test_archive_time_after_challenge(self):
  self.anchor["published_utc_claim"]="2026-11-21T00:00:00Z"
  self.pack();self.reject("CLAIMED_PUBLICATION_ORDER")
 def test_observation_before_publication(self):
  self.envelope["archive_capture"]["observed_utc_claim"]="2026-11-01T00:00:00Z"
  self.reject("CLAIMED_PUBLICATION_ORDER")
 def test_bad_calendar(self):
  self.anchor["published_utc_claim"]="2026-02-30T00:00:00Z"
  self.pack();self.reject("UTC_INVALID")
 def test_log_key_fork(self):
  self.anchor["log_key_sha256"]="f"*64;self.pack();self.reject("LOG_KEY_FORK")
 def test_old_root_fork(self):
  self.anchor["old_checkpoint_sha256"]="f"*64;self.pack();self.reject("OLD_ROOT_FORK")
 def test_bad_merkle_proof(self):
  self.envelope["consistency_proof"][0]="f"*64
  self.reject("CONSISTENCY_MISMATCH")
 def test_forged_new_signature(self):
  self.new["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.reject("SIGNATURE_INVALID")
 def test_changed_trust_pin(self):
  self.envelope["trust_pin"]="f"*64
  self.reject("FROZEN_TRUST_CHANGED")
 def test_fixed_external_pin_blocks_whole_repin(self):
  previous=self.fixed
  self.anchor["public_record_id"]="attacker-record-001"
  self.envelope["archive_capture"]["archive_record_id"]="attacker-record-001"
  raw=canon(self.anchor)
  self.envelope["archive_capture"]["raw_base64"]=base64.b64encode(raw).decode()
  self.envelope["archive_capture"]["raw_sha256"]=sha(raw)
  self.fixed=previous
  self.reject("EXTERNAL_ANCHOR_PIN_CHANGED")
 def test_all_pins_controlled_repin_counterexample(self):
  self.key=Ed25519PrivateKey.generate()
  self.resign()
  self.trust["public_key_pem"]=self.pem()
  self.trust["key_sha256"]=sha(self.pem().encode())
  self.trust["old_checkpoint_sha256"]=sha(canon(self.old))
  self.envelope["trust_pin"]=sha(canon(self.trust))
  self.anchor["old_checkpoint_sha256"]=sha(canon(self.old))
  self.anchor["log_key_sha256"]=sha(self.pem().encode())
  self.pack()
  r=self.check()
  self.assertTrue(r["fixed_candidate_bytes_match"])
  self.assertFalse(r["external_root_authenticated"])
 def test_capture_authority_cannot_be_promoted(self):
  self.envelope["physical_act_allowed"]=True;self.reject("ENVELOPE_SCHEMA")
 def test_quarantine(self):
  r=assess({})
  self.assertEqual(r["classification"],"QUARANTINE_HOLD")
  self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
