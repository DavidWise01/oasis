import base64,json,unittest
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec,ed25519
from pinned_note import verify,assess,canonical,digest

def b64(x):return base64.b64encode(x).decode()
class PinnedNote388(unittest.TestCase):
 def setUp(self):
  self.private=ec.generate_private_key(ec.SECP256R1())
  self.algorithm="ECDSA_P256_SHA256"
  self.target=canonical({"mediaType":"application/vnd.dev.sigstore.trustedroot+json","tlogs":[]})
  self.trust={"schema":"AETHER-388/pinned-key-v1","issuer_claim":"sigstore-tuf-rekor",
   "key_pem":"","key_sha256":"","algorithm":self.algorithm,
   "tuf_target_sha256":digest(self.target),"tuf_target_b64":b64(self.target)}
  self.issue()
 def issue(self):
  pem=self.private.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.trust["key_pem"]=pem;self.trust["key_sha256"]=digest(pem.encode())
  self.root=b'R'*32;self.treeid="1193050959916656506"
  msg=f"rekor.sigstore.dev - {self.treeid}\n3\n{b64(self.root)}\n"
  if self.algorithm=="ED25519": sig=self.private.sign(msg.encode())
  else:sig=self.private.sign(msg.encode(),ec.ECDSA(hashes.SHA256()))
  note=msg+"\n— rekor.sigstore.dev "+b64(b"HINT"+sig)+"\n"
  self.data={"treeID":self.treeid,"treeSize":3,"rootHash":self.root.hex(),
             "signedTreeHead":note,"inactiveShards":[]}
  self.raw=json.dumps(self.data,separators=(",",":")).encode()
  self.pin=digest(canonical(self.trust))
 def check(self):return verify(self.raw,self.trust,self.pin)
 def reject(self,error):
  with self.assertRaisesRegex(ValueError,error):self.check()
 def refresh(self):self.pin=digest(canonical(self.trust))
 def raw_again(self):self.raw=json.dumps(self.data,separators=(",",":")).encode()
 def test_valid_ecdsa_but_hold(self):
  result=self.check()
  self.assertTrue(result["signed_note_valid_against_caller_pin"])
  self.assertFalse(result["tuf_chain_verified"])
  self.assertFalse(result["historical_finality_verified"])
 def test_ed25519_valid(self):
  self.private=ed25519.Ed25519PrivateKey.generate();self.algorithm="ED25519"
  self.trust["algorithm"]="ED25519";self.issue()
  self.assertTrue(self.check()["signed_note_valid_against_caller_pin"])
 def test_signature_tampered(self):
  self.data["signedTreeHead"]=self.data["signedTreeHead"].replace("— rekor.sigstore.dev ","— rekor.sigstore.dev "+"SG9uZQ==")
  self.raw_again();self.reject("BASE64_INVALID|BASE64_NOT_CANONICAL|CHECKPOINT_SIGNATURE_INVALID")
 def test_signature_wrong_private_key(self):
  previous_pem=self.trust["key_pem"];previous_hash=self.trust["key_sha256"]
  self.private=ec.generate_private_key(ec.SECP256R1());self.issue()
  self.trust["key_pem"]=previous_pem;self.trust["key_sha256"]=previous_hash
  self.refresh();self.reject("CHECKPOINT_SIGNATURE_INVALID")
 def test_wrong_algorithm(self):
  self.trust["algorithm"]="ED25519";self.refresh();self.reject("KEY_ALGORITHM")
 def test_wrong_root(self):
  self.data["rootHash"]="f"*64;self.raw_again();self.reject("NOTE_ROOT_MISMATCH")
 def test_tree_size_fork(self):
  self.data["treeSize"]=7;self.raw_again();self.reject("NOTE_TREE_SIZE")
 def test_bad_key_pin(self):
  self.trust["key_sha256"]="f"*64;self.refresh();self.reject("KEY_PIN_CHANGED")
 def test_wrong_fixed_trust_pin(self):
  self.pin="f"*64;self.reject("TRUST_PIN_CHANGED")
 def test_changed_tuf_target(self):
  self.trust["tuf_target_b64"]=b64(b"alternate");self.refresh();self.reject("TUF_TARGET_HASH_CHANGED")
 def test_fake_issuer(self):
  self.trust["issuer_claim"]="attacker";self.refresh();self.reject("ISSUER_CLAIM")
 def test_unknown_response_key(self):
  self.data["authority"]=True;self.raw_again();self.reject("RESPONSE_SCHEMA")
 def test_response_pin(self):
  with self.assertRaisesRegex(ValueError,"BODY_PIN_CHANGED"):
   verify(self.raw,self.trust,self.pin,"f"*64)
 def test_entire_key_repin_counterexample(self):
  self.private=ec.generate_private_key(ec.SECP256R1());self.issue()
  result=self.check();self.assertTrue(result["signed_note_valid_against_caller_pin"])
  self.assertFalse(result["independently_trusted_key_verified"])
 def test_missing_signature(self):
  self.data["signedTreeHead"]=self.data["signedTreeHead"].split("\n\n")[0]
  self.raw_again();self.reject("NOTE_ORIGIN|NOTE_SIGNATURE_LINE")
 def test_quarantine(self):
  result=assess(b'bad',self.trust,self.pin)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
