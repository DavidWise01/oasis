import base64,json,unittest
from pathlib import Path
from verify_real_rekor import (TARGET_PATH,CHECKPOINT_PATH,TARGET_BLOB_SHA1,
 CHECKPOINT_BLOB_SHA1,blob_sha,sha,verify,assess,key_from_target)

class RealRekor396(unittest.TestCase):
 def setUp(self):
  self.target=TARGET_PATH.read_bytes()
  self.checkpoint=CHECKPOINT_PATH.read_bytes()
 def check(self,**kw):return verify(self.target,self.checkpoint,**kw)
 def reject(self,pattern,**kw):
  with self.assertRaisesRegex(ValueError,pattern):self.check(**kw)
 def mutate_checkpoint(self,edit):
  obj=json.loads(self.checkpoint);edit(obj)
  self.checkpoint=json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
 def mutate_target(self,edit):
  obj=json.loads(self.target);edit(obj)
  self.target=json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
 def test_real_observed_signature_passes_hold(self):
  result=self.check()
  self.assertTrue(result["cryptographic_signature_valid_against_published_key"])
  self.assertEqual(result["tree_size"],4068928388)
  self.assertFalse(result["tuf_chain_verified"])
  self.assertFalse(result["historical_finality_verified"])
 def test_fixed_source_git_blobs(self):
  self.assertEqual(blob_sha(self.target),TARGET_BLOB_SHA1)
  self.assertEqual(blob_sha(self.checkpoint),CHECKPOINT_BLOB_SHA1)
 def test_real_log_id_matches_public_key(self):
  _,kid,_=key_from_target(self.target)
  self.assertEqual(kid[:4],bytes.fromhex("c0d23d6a"))
 def test_modified_checkpoint_source_rejected(self):
  self.checkpoint+=b" "
  self.reject("CHECKPOINT_SOURCE_CHANGED")
 def test_modified_target_source_rejected(self):
  self.target+=b" "
  self.reject("TARGET_SOURCE_CHANGED")
 def test_forged_signature_invalid(self):
  def edit(obj):
   note=obj["signedTreeHead"]
   front,b64s=note.rsplit("— rekor.sigstore.dev ",1)
   payload=bytearray(base64.b64decode(b64s.strip()))
   payload[-1]^=1
   obj["signedTreeHead"]=front+"— rekor.sigstore.dev "+base64.b64encode(payload).decode()+"\n"
  self.mutate_checkpoint(edit)
  self.reject("REKOR_SIGNATURE_INVALID",enforce_source_blobs=False)
 def test_swapped_root_rejected(self):
  self.mutate_checkpoint(lambda obj:obj.update(rootHash="f"*64))
  self.reject("NOTE_ROOT_MISMATCH",enforce_source_blobs=False)
 def test_swapped_size_rejected(self):
  self.mutate_checkpoint(lambda obj:obj.update(treeSize=1))
  self.reject("NOTE_TREE_SIZE",enforce_source_blobs=False)
 def test_changed_log_origin_rejected(self):
  self.mutate_checkpoint(lambda obj:obj.update(treeID="999"))
  self.reject("NOTE_ORIGIN",enforce_source_blobs=False)
 def test_swapped_public_key_rejected(self):
  self.mutate_target(lambda obj:obj["tlogs"][0]["publicKey"].update(rawBytes=base64.b64encode(b"x").decode()))
  self.reject("LOG_KEY_ID_MISMATCH",enforce_source_blobs=False)
 def test_missing_log_rejected(self):
  self.mutate_target(lambda obj:obj.update(tlogs=[]))
  self.reject("REKOR_KEY_SELECTION",enforce_source_blobs=False)
 def test_duplicated_log_rejected(self):
  self.mutate_target(lambda obj:obj["tlogs"].append(obj["tlogs"][0]))
  self.reject("REKOR_KEY_SELECTION",enforce_source_blobs=False)
 def test_bad_key_algorithm_rejected(self):
  self.mutate_target(lambda obj:obj["tlogs"][0]["publicKey"].update(keyDetails="PKIX_ED25519"))
  self.reject("LOG_KEY_ALGORITHM",enforce_source_blobs=False)
 def test_signature_hint_rejected(self):
  def edit(obj):
   front,encoded=obj["signedTreeHead"].rsplit("— rekor.sigstore.dev ",1)
   payload=bytearray(base64.b64decode(encoded.strip()))
   payload[0]^=1
   obj["signedTreeHead"]=front+"— rekor.sigstore.dev "+base64.b64encode(payload).decode()+"\n"
  self.mutate_checkpoint(edit)
  self.reject("SIGNATURE_KEY_HINT_MISMATCH",enforce_source_blobs=False)
 def test_no_authority_from_source_repin(self):
  result=self.check(enforce_source_blobs=False)
  self.assertFalse(result["independent_key_provenance_verified"])
  self.assertFalse(result["trusted_timestamp_verified"])
 def test_quarantine(self):
  r=assess(b"{}",b"{}",enforce_source_blobs=False)
  self.assertEqual(r["classification"],"QUARANTINE_HOLD")
  self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
