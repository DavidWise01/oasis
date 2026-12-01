import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from unified_replay import (FIXTURE,SOURCE_URL,REQUIRED_RECORDS,assess,
  qualify_checkpoint,replay,sha)
class UnifiedReplay395(unittest.TestCase):
 def setUp(self):
  self.raw=FIXTURE.read_bytes()
  self.source={"schema":"AETHER-395/source-v1","url":SOURCE_URL,
   "mode":"WEB_EXTRACTED_JSON","claimed_utc":"2026-11-30T23:00:00Z",
   "expected_sha256":sha(self.raw)}
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.archive=Path(temp.name)
  for name in REQUIRED_RECORDS:
   dest=self.archive/name;dest.parent.mkdir(parents=True,exist_ok=True)
   dest.write_bytes(b"dummy")
  self.manifest={"classification":"TUF_CLIENT_TRANSCRIPT_HOLD"}
  (self.archive/"manifest.json").write_text(json.dumps(self.manifest))
  self.archive_sha="a"*64
 def check(self):
  with patch("unified_replay.phase394.verify_archive",return_value={"manifest_sha256":self.archive_sha,"record_count":6}):
   return replay(self.archive,self.raw,self.source,expected_archive_manifest_sha256=self.archive_sha)
 def reject(self,why):
  with self.assertRaisesRegex(ValueError,why):self.check()
 def test_real_observation_structural_hold(self):
  result=qualify_checkpoint(self.raw,self.source)
  self.assertEqual(result["checkpoint_tree_id"],"1193050959916656506")
  self.assertEqual(result["checkpoint_tree_size"],4068928388)
  self.assertEqual(result["inactive_shards"],2)
  self.assertFalse(result["signed_note_verified_with_trusted_key"])
 def test_replay_label_always_hold(self):
  result=self.check()
  self.assertEqual(result["classification"],"REKOR_AND_TUF_TRANSCRIPT_REPLAY_HOLD")
  self.assertFalse(result["live_tuf_run_independently_attested"])
 def test_wrong_record_pin(self):
  self.source["expected_sha256"]="f"*64
  self.reject("CHECKPOINT_DIGEST_CHANGED")
 def test_modified_checkpoint_rejected(self):
  self.raw=self.raw.replace(b"4068928388",b"4068928387")
  self.reject("CHECKPOINT_DIGEST_CHANGED")
 def test_repin_fields_cannot_authenticate(self):
  self.raw=self.raw.replace(b"4068928388",b"4068928387")
  self.source["expected_sha256"]=sha(self.raw)
  self.reject("NOTE_TREE_SIZE")
 def test_false_origin(self):
  self.source["url"]="https://attacker.example/log"
  self.reject("SOURCE_URL")
 def test_untrusted_capture_mode(self):
  self.source["mode"]="ATTESTED_TLS"
  self.reject("SOURCE_MODE")
 def test_extra_source_property(self):
  self.source["authority"]="PASS";self.reject("SOURCE_SCHEMA")
 def test_manifest_replaced(self):
  (self.archive/"manifest.json").write_text(json.dumps({"classification":"SIMULATED_TUF_HOLD"}))
  self.reject("LIVE_TUF_TRANSCRIPT_REQUIRED")
 def test_missing_record(self):
  (self.archive/"metadata/targets.json").unlink()
  self.reject("ARCHIVE_FILE_SET_CHANGED")
 def test_unexpected_record(self):
  (self.archive/"forged.json").write_bytes(b"extra")
  self.reject("ARCHIVE_FILE_SET_CHANGED")
 def test_symlink_rejected(self):
  (self.archive/"metadata/snapshot.json").unlink()
  (self.archive/"metadata/snapshot.json").symlink_to(self.archive/"manifest.json")
  self.reject("ARCHIVE_SYMLINK")
 def test_manifest_external_pin(self):
  with patch("unified_replay.phase394.verify_archive",return_value={"manifest_sha256":"a"*64,"record_count":6}):
   with self.assertRaisesRegex(ValueError,"ARCHIVE_MANIFEST_PIN_CHANGED"):
    replay(self.archive,self.raw,self.source,expected_archive_manifest_sha256="b"*64)
 def test_capture_claim_not_trusted(self):
  self.source["mode"]="DIRECT_HTTPS_CAPTURE"
  out=self.check()
  self.assertFalse(out["transport_attested"])
  self.assertFalse(out["trusted_timestamp_verified"])
 def test_quarantine_rejects_missing_archive(self):
  out=assess(replay,self.archive/"missing",self.raw,self.source,
             expected_archive_manifest_sha256=self.archive_sha)
  self.assertEqual(out["classification"],"QUARANTINE_HOLD")
  self.assertFalse(out["physical_act_allowed"])
if __name__=="__main__":unittest.main()
