import base64,copy,gzip,unittest
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import hashes
from native_full_chain import build,qualify,sha,rawsha,canon
from cloudtrail_key_provenance import signing_bytes
class NativeFullChain353(unittest.TestCase):
 def setUp(self):self.x=build()
 def check(self):return qualify(self.x)
 def test_native_rsa_to_redaction_to_key_capture(self):
  r=self.check()
  self.assertTrue(r["synthetic_native_rsa_chain_executed"])
  self.assertTrue(r["synthetic_redaction_replayed"])
  self.assertTrue(r["synthetic_key_readback_matched"])
  self.assertEqual(r["digests_checked"],2)
 def test_governance_hold(self):
  r=self.check()
  self.assertEqual(r["operational_authority"],"HOLD")
  self.assertEqual(r["physical_qualification_percent"],0)
  self.assertFalse(r["independent_witness_custody_verified"])
 def test_signed_log_gzip_substitution(self):
  self.x["bundle312"]["log_gzip_b64"]=base64.b64encode(gzip.compress(b'{"Records":[]}',mtime=0)).decode()
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_rsa_metadata_signature_corrupt(self):
  self.x["bundle312"]["digests"][1]["metadata_signature_hex"]="0"*512
  self.x["plan351"]["native_bundle_sha256"]=sha(self.x["bundle312"])
  self.x["plan352"]["native_bundle_sha256"]=sha(self.x["bundle312"])
  with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RSA_SIGNATURE_INVALID"):self.check()
 def test_key_der_replaced(self):
  self.x["capture352"]["keys"][0]["Value"]=base64.b64encode(b"wrong-der").decode()
  with self.assertRaisesRegex(ValueError,"PUBLIC_KEY_DER_INVALID"):self.check()
 def test_signature_key_replaced_in_bundle(self):
  self.x["bundle312"]["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="f"*32
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_event_id_in_fixture_substituted(self):
  self.x["fixture350"]["events"][1]["eventID"]="forged"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_redaction_not_allowlisted(self):
  self.x["manifest351"]["records"][1]["removed_fields"]=["eventID"]
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_prior_checkpoint_swapped(self):
  self.x["external352"]="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_CHECKPOINT_PIN_CHANGED"):self.check()
 def test_checkpoint_receipt_corrupted(self):
  self.x["checkpoint352"]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check()
 def test_missing_signed_digest(self):
  self.x["bundle312"]["digests"].pop()
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_previous_witness_replaced(self):
  self.x["prior349"]["head"]="replaced"
  with self.assertRaisesRegex(ValueError,"PRIOR_WITNESS_HISTORY_CHANGED"):self.check()
 def test_reissued_key_material_cannot_override_frozen_pin(self):
  self.x["capture352"]["keys"][0]["Fingerprint"]="b"*32
  with self.assertRaisesRegex(ValueError,"AWS_KEY_READBACK_DIFFERS_FROM_312"):self.check()
 def test_earlier_witness_signature_forged(self):
  self.x["witness350"]["signature_b64"]=base64.b64encode(b"q"*64).decode()
  with self.assertRaisesRegex(ValueError,"WITNESS_SIGNATURE_INVALID"):self.check()
 def test_data_event_time_rewritten_in_fixture(self):
  self.x["fixture350"]["events"][0]["eventTime"]="2026-11-27T01:00:00Z"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_source_bundle_external_pin_mismatch(self):
  self.x["external_bundle"]="0"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_BUNDLE_PIN_CHANGED"):self.check()
if __name__=="__main__":unittest.main()
