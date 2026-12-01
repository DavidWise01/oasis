import json,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace
from evidence_transcript import capture,verify_archive,assess,sha,PHASE

ROOT_PATH=PHASE/"393/evidence/sigstore-root-history-10.json"
TARGET=b'{"tlogs":[],"mediaType":"synthetic"}'
META=b'{"signed":{"_type":"synthetic"},"signatures":[]}'
class MockUpdater:
 def __init__(self,**kwargs):
  self.opts=kwargs
 def refresh(self):
  for role in ("root","timestamp","snapshot","targets"):
   (Path(self.opts["metadata_dir"])/(role+".json")).write_bytes(META)
 def get_targetinfo(self,name):
  assert name=="trusted_root.json"
  return SimpleNamespace(length=len(TARGET),hashes={"sha256":sha(TARGET)})
 def download_target(self,info):
  p=Path(self.opts["target_dir"])/"trusted_root.json"
  p.write_bytes(TARGET)
  return str(p)
class Transcript394(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.base=Path(self.tmp.name)
  self.work=self.base/"work";self.archive=self.base/"archive"
  self.root=ROOT_PATH.read_bytes()
 def runit(self,factory=MockUpdater,clock=None):
  return capture(self.root,self.work,self.archive,online=True,
                 updater_factory=factory,clock=clock)
 def test_offline_default(self):
  self.assertEqual(capture(b"",self.work,self.archive)["classification"],"NOT_ATTEMPTED_HOLD")
  self.assertFalse(self.archive.exists())
 def test_reproducible_synthetic_archive(self):
  x=self.runit()
  self.assertEqual(x["classification"],"INJECTED_UPDATER_TRANSCRIPT_HOLD")
  self.assertFalse(x["independent_custody_verified"])
  replay=verify_archive(self.archive)
  self.assertEqual(replay["record_count"],6)
 def test_archive_immutable_no_overwrite(self):
  self.runit()
  with self.assertRaisesRegex(ValueError,"ARCHIVE_EXISTS_OR_SYMLINK"):self.runit()
 def test_tamper_target_rejected(self):
  self.runit()
  (self.archive/"trusted_root.json").write_bytes(b"attacker")
  with self.assertRaisesRegex(ValueError,"RECORD_FORK"):verify_archive(self.archive)
 def test_tamper_metadata_rejected(self):
  self.runit()
  (self.archive/"metadata/timestamp.json").write_bytes(b"attacker")
  with self.assertRaisesRegex(ValueError,"RECORD_FORK"):verify_archive(self.archive)
 def test_missing_metadata_rejected(self):
  class Missing(MockUpdater):
   def refresh(self):
    for role in ("root","snapshot","targets"):
     (Path(self.opts["metadata_dir"])/(role+".json")).write_bytes(META)
  with self.assertRaises(FileNotFoundError):self.runit(Missing)
 def test_target_digest_mismatch(self):
  class WrongHash(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(length=len(TARGET),hashes={"sha256":"f"*64})
  with self.assertRaisesRegex(ValueError,"TARGET_DIGEST"):self.runit(WrongHash)
 def test_target_length_mismatch(self):
  class WrongSize(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(length=len(TARGET)+1,hashes={"sha256":sha(TARGET)})
  with self.assertRaisesRegex(ValueError,"TARGET_LENGTH"):self.runit(WrongSize)
 def test_target_path_escape(self):
  class Escape(MockUpdater):
   def download_target(self,info):
    p=Path(self.opts["target_dir"]).parent/"escape.json"
    p.write_bytes(TARGET);return str(p)
  with self.assertRaisesRegex(ValueError,"PATH_ESCAPE"):self.runit(Escape)
 def test_target_json_invalid(self):
  class InvalidJson(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(length=3,hashes={"sha256":sha(b"bad")})
   def download_target(self,info):
    p=Path(self.opts["target_dir"])/"trusted_root.json";p.write_bytes(b"bad")
    return str(p)
  with self.assertRaisesRegex(ValueError,"TARGET_JSON"):self.runit(InvalidJson)
 def test_missing_tlogs(self):
  class WrongShape(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(length=2,hashes={"sha256":sha(b"{}")})
   def download_target(self,info):
    p=Path(self.opts["target_dir"])/"trusted_root.json";p.write_bytes(b"{}")
    return str(p)
  with self.assertRaisesRegex(ValueError,"TARGET_SCHEMA"):self.runit(WrongShape)
 def test_invalid_clock(self):
  with self.assertRaisesRegex(ValueError,"CLOCK_TYPE"):
   self.runit(clock=lambda:datetime(2026,11,30))
 def test_wrong_bootstrap(self):
  self.root+=b" "
  with self.assertRaisesRegex(ValueError,"ROOT_SOURCE_BLOB_CHANGED"):self.runit()
 def test_replay_missing_record(self):
  self.runit();(self.archive/"metadata/root.json").unlink()
  with self.assertRaises(FileNotFoundError):verify_archive(self.archive)
 def test_quarantine(self):
  self.root+=b" "
  x=assess(capture,self.root,self.work,self.archive,online=True,updater_factory=MockUpdater)
  self.assertEqual(x["classification"],"QUARANTINE_HOLD")
  self.assertFalse(x["physical_act_allowed"])
 def test_archive_policy_flags(self):
  self.runit()
  p=self.archive/"manifest.json";obj=json.loads(p.read_bytes())
  self.assertFalse(obj["independent_bootstrap_custody_verified"])
  obj["operational_authority"]="PASS";p.write_text(json.dumps(obj))
  with self.assertRaisesRegex(ValueError,"AUTHORITY_CHANGED"):verify_archive(self.archive)
if __name__=="__main__":unittest.main()
