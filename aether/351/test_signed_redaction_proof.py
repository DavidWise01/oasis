import base64,copy,gzip,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"350"))
import test_event_fixture_provenance as fixtures350
from signed_redaction_proof import verify,sha,rawsha,canon,qualify312
class SignedRedaction351(unittest.TestCase):
 def setUp(self):
  self.f=fixtures350.FixtureProvenance350();self.f.setUp()
  f=self.f
  self.source=copy.deepcopy(f.fixture["events"])
  for i,event in enumerate(self.source):
   event["userIdentity"]={"accountId":"synthetic-private-"+str(i)}
  raw=canon({"Records":self.source})
  self.bundle={"log_gzip_b64":base64.b64encode(gzip.compress(raw,mtime=0)).decode()}
  self.manifest={"schema":"AETHER-351/redaction-manifest-v1",
    "source_log_uncompressed_sha256":rawsha(raw),
    "source_bundle_sha256":sha(self.bundle),
    "source_event_ids":f.plan["expected_event_ids"][:],
    "redaction_policy":"remove-only-allowlist-v1",
    "records":[{"event_id":src["eventID"],
       "source_event_sha256":sha(src),
       "redacted_event_sha256":sha(red),
       "removed_fields":["userIdentity"]}
       for src,red in zip(self.source,f.fixture["events"])]}
  f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  f.fixture["source_digest_sha256"]=rawsha(raw)
  f.plan["fixture_sha256"]=sha(f.fixture);f.pin=sha(f.plan);f.sign()
  self.plan={"schema":"AETHER-351/redaction-proof-v1",
      "source350_plan_sha256":sha(f.plan),
      "fixture350_sha256":sha(f.fixture),
      "witness350_sha256":sha(f.receipt),
      "native_bundle_sha256":sha(self.bundle),
      "redaction_manifest_sha256":sha(self.manifest),
      "external_bundle_anchor_sha256":sha(self.bundle)}
  self.pin=sha(self.plan)
  self.external=sha(self.bundle)
 def check(self,valid_native=True):
  f=self.f
  with patch("signed_redaction_proof.qualify312",
    return_value={"cloudtrail_signature_matches_selected_key":valid_native}):
   return verify(self.plan,self.pin,f.plan,f.fixture,f.prev,f.receipt,
     f.external,self.bundle,self.manifest,self.external)
 def resign350(self):
  f=self.f
  f.plan["fixture_sha256"]=sha(f.fixture);f.pin=sha(f.plan);f.sign()
  self.plan["source350_plan_sha256"]=sha(f.plan)
  self.plan["fixture350_sha256"]=sha(f.fixture)
  self.plan["witness350_sha256"]=sha(f.receipt)
  self.plan["redaction_manifest_sha256"]=sha(self.manifest)
  self.pin=sha(self.plan)
 def resign_bundle(self):
  self.manifest["source_bundle_sha256"]=sha(self.bundle)
  self.f.fixture["source_digest_sha256"]=rawsha(gzip.decompress(base64.b64decode(self.bundle["log_gzip_b64"])))
  self.f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  self.plan["native_bundle_sha256"]=sha(self.bundle)
  self.plan["external_bundle_anchor_sha256"]=sha(self.bundle)
  self.external=sha(self.bundle)
  self.resign350()
 def test_exact_replay(self):
  result=self.check();self.assertTrue(result["deterministic_redaction_replayed"])
  self.assertEqual(result["replayed_event_count"],3)
 def test_hold(self):
  r=self.check();self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["aws_key_origin_independently_authenticated"])
 def test_native_rsa_gate_false(self):
  with self.assertRaisesRegex(ValueError,"FROZEN_312_RSA_REJECTED"):
   self.check(False)
 def test_source350_pin_changed(self):
  self.f.plan["expected_sequence"]=0
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source350_plan_sha256"):
   self.check()
 def test_external_bundle_pin_wrong(self):
  self.external="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_BUNDLE_PIN_CHANGED"):self.check()
 def test_missing_source_event(self):
  self.source.pop()
  raw=canon({"Records":self.source})
  self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
  self.manifest["source_log_uncompressed_sha256"]=rawsha(raw)
  self.resign_bundle()
  with self.assertRaisesRegex(ValueError,"SIGNED_SOURCE_EVENT_MISSING_OR_DUPLICATED"):
   self.check()
 def test_duplicate_source_event(self):
  self.source.append(copy.deepcopy(self.source[0]))
  raw=canon({"Records":self.source})
  self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
  self.manifest["source_log_uncompressed_sha256"]=rawsha(raw)
  self.resign_bundle()
  with self.assertRaisesRegex(ValueError,"SIGNED_SOURCE_EVENT_MISSING_OR_DUPLICATED"):
   self.check()
 def test_forbidden_redaction(self):
  self.manifest["records"][0]["removed_fields"]=["eventID"]
  self.f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  self.resign350()
  with self.assertRaisesRegex(ValueError,"REMOVAL_PATH_POLICY_INVALID"):self.check()
 def test_unordered_redactions(self):
  self.manifest["records"][0]["removed_fields"]=["userIdentity","sourceIPAddress"]
  self.f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  self.resign350()
  with self.assertRaisesRegex(ValueError,"REMOVAL_PATH_POLICY_INVALID"):self.check()
 def test_changed_redacted_content(self):
  self.f.fixture["events"][0]["requestParameters"]["key"]="forged"
  self.resign350()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_SELECTOR_CHANGED"):
   self.check()
 def test_missing_removed_field_in_original(self):
  self.source[0].pop("userIdentity")
  raw=canon({"Records":self.source})
  self.bundle["log_gzip_b64"]=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
  self.manifest["source_log_uncompressed_sha256"]=rawsha(raw)
  self.manifest["records"][0]["source_event_sha256"]=sha(self.source[0])
  self.resign_bundle()
  with self.assertRaisesRegex(ValueError,"REDACTION_PATH_NOT_PRESENT"):
   self.check()
 def test_redacted_hash_changed(self):
  self.manifest["records"][1]["redacted_event_sha256"]="f"*64
  self.f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  self.resign350()
  with self.assertRaisesRegex(ValueError,"REDACTION_NOT_REPRODUCIBLE"):self.check()
 def test_source_hash_changed(self):
  self.manifest["records"][1]["source_event_sha256"]="f"*64
  self.f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  self.resign350()
  with self.assertRaisesRegex(ValueError,"SOURCE_EVENT_BYTES_CHANGED"):self.check()
 def test_wrong_manifest_source_digest(self):
  self.manifest["source_log_uncompressed_sha256"]="f"*64
  self.f.fixture["redaction_manifest_sha256"]=sha(self.manifest)
  self.resign350()
  with self.assertRaisesRegex(ValueError,"ORIGINAL_LOG_SHA256_CHANGED"):self.check()
 def test_changed_previous_witness(self):
  self.f.prev["head"]="forged"
  with self.assertRaisesRegex(ValueError,"PRIOR_WITNESS_HISTORY_CHANGED"):self.check()
 def test_pins_recomputed_by_one_controller_still_hold(self):
  out=self.check()
  self.assertFalse(out["third_party_historical_checkpoint_verified"])
  self.assertFalse(out["independent_redaction_audit_verified"])
if __name__=="__main__":unittest.main()
