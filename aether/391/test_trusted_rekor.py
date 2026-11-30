import base64,json,unittest
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec,ed25519
from trusted_rekor import assess,extract_key,sha,verify,verify_note

def b64(x):return base64.b64encode(x).decode()
class TrustedRekor391(unittest.TestCase):
 def setUp(self):
  self.private=ec.generate_private_key(ec.SECP256R1())
  self.algorithm="PKIX_ECDSA_P256_SHA_256"
  self.issued="2026-11-30T12:00:00Z"
  self.refresh()
 def refresh(self):
  der=self.private.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
  self.entry={"baseUrl":"https://rekor.sigstore.dev","logId":{"keyId":b64(bytes.fromhex(sha(der)))},
   "publicKey":{"rawBytes":b64(der),"keyDetails":self.algorithm,
                "validFor":{"start":"2021-01-01T00:00:00Z"}}}
  self.target=json.dumps({"mediaType":"application/vnd.dev.sigstore.trustedroot+json;version=0.1",
              "tlogs":[self.entry]},separators=(",",":")).encode()
  head="rekor.sigstore.dev - 1193050959916656506\n1\n"+b64(b"A"*32)+"\n"
  if self.algorithm=="PKIX_ECDSA_P256_SHA_256":
   signature=self.private.sign(head.encode(),ec.ECDSA(hashes.SHA256()))
  else:signature=self.private.sign(head.encode())
  self.note=(head+"\n— rekor.sigstore.dev "+b64(b"HINT"+signature)+"\n").encode()
  self.receipt={"classification":"TUF_CLIENT_VERIFIED_HOLD",
    "tuf_client_executed":True,"target_sha256":sha(self.target),"target_name":"trusted_root.json",
    "bootstrap_root_sha256":"a"*64,"target_bytes":len(self.target),
    "reasons":["BOOTSTRAP_ROOT_OUTSIDE_CUSTODY_UNVERIFIED"],
    "operational_authority":"HOLD","physical_act_allowed":False,
    "physical_qualification_percent":0,"independent_custody_verified":False,
    "trusted_timestamp_verified":False,"historical_finality_verified":False,
    "rekor_checkpoint_signature_verified":False}
 def align_receipt(self):
  self.receipt["target_sha256"]=sha(self.target)
  self.receipt["target_bytes"]=len(self.target)
 def check(self):
  head=self.note.decode().split("\n")
  # The full raw Rekor v1 JSON response is the source of the signed note.
  response={"treeID":"1193050959916656506","treeSize":1,
            "rootHash":(b"A"*32).hex(),"signedTreeHead":self.note.decode(),
            "inactiveShards":[]}
  return verify(self.target,self.receipt,json.dumps(response,separators=(",",":")).encode(),self.issued)
 def reject(self,pattern):
  with self.assertRaisesRegex(ValueError,pattern):self.check()
 def test_valid_synthetic_receipt_hold(self):
  x=self.check();self.assertTrue(x["signature_valid_against_target_key"])
  self.assertFalse(x["independent_custody_verified"])
 def test_ed25519_key(self):
  self.private=ed25519.Ed25519PrivateKey.generate()
  self.algorithm="PKIX_ED25519";self.refresh()
  self.assertTrue(self.check()["key_selected_from_target"])
 def test_mock_receipt_rejected(self):
  self.receipt["classification"]="INJECTED_TUF_CLIENT_HOLD";self.reject("LIVE_TUF_REQUIRED")
 def test_false_execution_flag(self):
  self.receipt["tuf_client_executed"]=False;self.reject("LIVE_TUF_REQUIRED")
 def test_extra_receipt_field(self):
  self.receipt["privileged"]=True;self.reject("RECEIPT_SCHEMA")
 def test_changed_target_bytes(self):
  self.target+=b" ";self.reject("TARGET_RECEIPT_MISMATCH")
 def test_wrong_target_pin(self):
  self.receipt["target_sha256"]="f"*64;self.reject("TARGET_RECEIPT_MISMATCH")
 def test_bad_log_id(self):
  self.entry["logId"]["keyId"]=b64(b"x"*32)
  self.target=json.dumps({"tlogs":[self.entry]}).encode()
  self.align_receipt()
  self.reject("LOG_ID_KEY_BINDING")
 def test_missing_rekor_log(self):
  self.entry["baseUrl"]="https://different.example.org"
  self.target=json.dumps({"tlogs":[self.entry]}).encode()
  self.align_receipt()
  self.reject("REKOR_KEY_SELECTION")
 def test_ambiguous_rekor_key(self):
  self.target=json.dumps({"tlogs":[self.entry,self.entry]}).encode()
  self.align_receipt()
  self.reject("REKOR_KEY_SELECTION")
 def test_expired_key(self):
  self.entry["publicKey"]["validFor"]["end"]="2025-01-01T00:00:00Z"
  self.target=json.dumps({"tlogs":[self.entry]}).encode()
  self.align_receipt()
  self.reject("KEY_OUTSIDE_CLAIMED_VALIDITY")
 def test_forged_signature(self):
  head,tail=self.note.decode().split("\n\n")
  label,encoded=tail.strip().rsplit(" ",1)
  packed=base64.b64decode(encoded)
  mutated=packed[:-1]+bytes([packed[-1]^1])
  self.note=(head+"\n\n"+label+" "+b64(mutated)+"\n").encode()
  self.reject("SIGNED_NOTE_INVALID")
 def test_different_signing_key(self):
  old_note=self.note
  self.private=ec.generate_private_key(ec.SECP256R1())
  self.refresh();self.note=old_note
  self.reject("SIGNED_NOTE_INVALID")
 def test_different_note_origin(self):
  self.note=self.note.replace(b"rekor.sigstore.dev - ",b"wrong.example - ",1)
  self.reject("NOTE_ORIGIN|NOTE_FRAME")
 def test_inconsistent_algorithm(self):
  self.entry["publicKey"]["keyDetails"]="PKIX_ED25519"
  self.target=json.dumps({"tlogs":[self.entry]}).encode()
  self.align_receipt()
  self.reject("KEY_TYPE")
 def test_bad_date(self):
  self.issued="2026-02-30T12:00:00Z";self.reject("UTC_INVALID")
 def test_controller_repin_still_hold(self):
  self.private=ec.generate_private_key(ec.SECP256R1());self.refresh()
  self.assertFalse(self.check()["historical_root_custody_verified"])
 def test_quarantine(self):
  q=assess(b"",{},b"","2026-11-30T12:00:00Z")
  self.assertEqual(q["classification"],"QUARANTINE_HOLD")
  self.assertFalse(q["physical_act_allowed"])
if __name__=="__main__":unittest.main()
