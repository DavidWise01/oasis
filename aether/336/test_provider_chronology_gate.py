import base64,copy,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from provider_chronology_gate import verify,sha,canon,rawhash
class ProviderChronology336(unittest.TestCase):
 def setUp(self):
  self.s335={"phase":335,"frozen":True};self.c335={"versionedObjects":["a","b","c"]}
  self.k=Ed25519PrivateKey.generate()
  pem=self.k.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  rows=[{"eventID":"event-336-"+str(i),"eventTime":f"2026-11-28T01:0{i+1}:00Z",
   "eventSource":"s3.amazonaws.com","eventName":"PutObject","recipientAccountId":"111111111111",
   "requestParameters":{"bucketName":"archive-336","key":f"challenge/obj{i}.json"}} for i in range(3)]
  raw=canon({"Records":rows})
  self.archive={"schema":"AETHER-336/observed-log-v1","archive_b64":base64.b64encode(raw).decode(),
     "archive_sha256":rawhash(raw),"records":copy.deepcopy(rows)}
  self.proof={"schema":"AETHER-336/qualified-rsa-claim-v1","archive_sha256":rawhash(raw),
     "rsa_verified":True,"digest_chain_head_sha256":"a"*64,"bundle_pin_sha256":"b"*64}
  self.prior={"schema":"AETHER-336/prior-v1","sequence":14,"challenge_id":"old-challenge-336",
     "head_sha256":"c"*64}
  self.plan={"schema":"AETHER-336/plan-v1","source335_plan_sha256":sha(self.s335),
    "source335_capture_sha256":sha(self.c335),"archive_sha256":sha(self.archive),
    "rsa_proof_sha256":sha(self.proof),"prior_checkpoint_sha256":sha(self.prior),
    "witness_pem":pem,"witness_pem_sha256":rawhash(pem.encode()),
    "challenge_id":"new-challenge-336","account":"111111111111","bucket":"archive-336",
    "keys":[f"challenge/obj{i}.json" for i in range(3)],
    "event_ids":["event-336-0","event-336-1","event-336-2"],"max_delay_seconds":120}
  self.resign()
 def resign(self):
  self.pin=sha(self.plan);self.issue()
 def issue(self,**changes):
  body={"schema":"AETHER-336/signed-checkpoint-v1","challenge_id":self.plan["challenge_id"],
   "source_plan_sha256":self.pin,"archive_sha256":sha(self.archive),
   "source335_capture_sha256":sha(self.c335),"prior_checkpoint_sha256":sha(self.prior),
   "prior_sequence":self.prior["sequence"],"sequence":self.prior["sequence"]+1,
   "event_ids":self.plan["event_ids"].copy(),
   "event_times":[f"2026-11-28T01:0{i+1}:00Z" for i in range(3)],
   "checkpoint_time_claim":"2026-11-28T01:04:00Z"}
  body.update(changes)
  self.cp={**body,"signature_b64":base64.b64encode(self.k.sign(canon(body))).decode()}
 def check(self):return verify(self.plan,self.pin,self.s335,self.c335,self.archive,self.proof,self.prior,self.cp)
 def test_success_but_hold(self):
  out=self.check();self.assertTrue(out["signed_provider_chronology_consistent"])
  self.assertFalse(out["true_challenge_before_response_verified"])
  self.assertEqual(out["physical_qualification_percent"],0)
 def test_witness_key_wrong(self):
  self.plan["witness_pem"]="invalid";self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_KEY_PIN_CHANGED"):self.check()
 def test_signature_forged(self):
  self.cp["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check()
 def test_event_account_substituted(self):
  self.archive["records"][0]["recipientAccountId"]="222222222222"
  with self.assertRaisesRegex(ValueError,"SOURCE_PIN_CHANGED:archive_sha256"):self.check()
 def test_duplicate_event(self):
  rows=self.archive["records"]+[copy.deepcopy(self.archive["records"][0])]
  raw=canon({"Records":rows})
  self.archive["archive_b64"]=base64.b64encode(raw).decode()
  self.archive["archive_sha256"]=rawhash(raw);self.proof["archive_sha256"]=rawhash(raw)
  self.plan["archive_sha256"]=sha(self.archive);self.plan["rsa_proof_sha256"]=sha(self.proof)
  self.resign()
  with self.assertRaisesRegex(ValueError,"EVENT_MISSING_DUPLICATED_OR_ALTERED"):self.check()
 def test_prior_changed(self):
  self.prior["sequence"]=9
  with self.assertRaisesRegex(ValueError,"SOURCE_PIN_CHANGED:prior_checkpoint_sha256"):self.check()
 def test_checkpoint_rollback(self):
  self.issue(sequence=14)
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
 def test_event_order(self):
  rows=copy.deepcopy(self.archive["records"]);rows[1]["eventTime"]="2026-11-28T01:00:00Z"
  raw=canon({"Records":rows})
  self.archive={"schema":"AETHER-336/observed-log-v1","archive_b64":base64.b64encode(raw).decode(),
                "archive_sha256":rawhash(raw),"records":rows}
  self.proof["archive_sha256"]=rawhash(raw)
  self.plan["archive_sha256"]=sha(self.archive);self.plan["rsa_proof_sha256"]=sha(self.proof)
  self.resign()
  with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_EVENT_ORDER_INVALID"):self.check()
 def test_checkpoint_before_events(self):
  self.issue(checkpoint_time_claim="2026-11-28T01:02:30Z")
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_BEFORE_EVENTS"):self.check()
 def test_event_ids_changed(self):
  self.issue(event_ids=["e1","e2","e3"])
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
 def test_source335_replayed(self):
  self.c335["versionedObjects"].append("d")
  with self.assertRaisesRegex(ValueError,"SOURCE_PIN_CHANGED:source335_capture_sha256"):self.check()
 def test_wrong_bucket(self):
  self.plan["bucket"]="other";self.resign()
  with self.assertRaisesRegex(ValueError,"EVENT_OBJECT_BINDING_CHANGED"):self.check()
 def test_archive_changed(self):
  self.archive["archive_b64"]=base64.b64encode(b"evil").decode()
  self.plan["archive_sha256"]=sha(self.archive);self.resign()
  with self.assertRaisesRegex(ValueError,"ARCHIVE_BYTES_CHANGED"):self.check()
 def test_rsa_archive_disagrees(self):
  self.proof["archive_sha256"]="0"*64
  self.plan["rsa_proof_sha256"]=sha(self.proof);self.resign()
  with self.assertRaisesRegex(ValueError,"RSA_LOG_ARCHIVE_DISAGREES"):self.check()
 def test_rsa_proof_missing(self):
  self.proof["rsa_verified"]=False
  self.plan["rsa_proof_sha256"]=sha(self.proof);self.resign()
  with self.assertRaisesRegex(ValueError,"RSA_QUALIFICATION_REQUIRED"):self.check()
 def test_challenge_replay(self):
  self.plan["challenge_id"]=self.prior["challenge_id"];self.resign()
  with self.assertRaisesRegex(ValueError,"CHALLENGE_REPLAYED"):self.check()
 def test_event_selector_changed(self):
  self.plan["event_ids"][0]="substituted";self.resign()
  with self.assertRaisesRegex(ValueError,"EVENT_MISSING_DUPLICATED_OR_ALTERED"):self.check()
if __name__=="__main__":unittest.main()
