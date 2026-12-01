import json,shutil,tempfile,unittest
from pathlib import Path
from verify_published_tuf import INITIAL,SOURCE,assess,check,read,verify_role,digest

class PublishedTuf397(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.folder=Path(temp.name)
  for file in SOURCE.iterdir():shutil.copy2(file,self.folder/file.name)
  self.root=self.folder/"10.root.json"
  shutil.copy2(INITIAL,self.root)
 def runit(self,now="2026-11-30T23:00:00Z"):
  return check(now=now,file_root=self.root,evidence=self.folder)
 def reject(self,reason):
  with self.assertRaisesRegex(ValueError,reason):self.runit()
 def modify(self,name,mutator):
  path=self.folder/name;obj=json.loads(path.read_bytes())
  mutator(obj);path.write_text(json.dumps(obj))
 def test_real_tuf_top_level_holds(self):
  result=self.runit()
  self.assertEqual(result["classification"],"PUBLISHED_TUF_CHAIN_SIGNATURES_VALID_HOLD")
  self.assertEqual(result["root_versions"],[10,11,12,13,14,15,16])
  self.assertFalse(result["bootstrap_independently_trusted"])
  self.assertFalse(result["trusted_timestamp_verified"])
 def test_trusted_root_hash(self):
  result=self.runit()
  self.assertEqual(result["target_sha256"],digest((self.folder/"trusted_root.json").read_bytes()))
 def test_forged_root_signatures(self):
  self.modify("11.root.json",lambda doc:doc.update(signatures=[]))
  self.reject("SIGNATURE_THRESHOLD_ROOT")
 def test_root_version_rollback(self):
  self.modify("14.root.json",lambda doc:doc["signed"].update(version=13))
  self.reject("ROOT_SEQUENCE")
 def test_modified_current_root(self):
  self.modify("root.json",lambda doc:doc["signed"].update(version=999))
  self.reject("CURRENT_ROOT_FORK")
 def test_expired_current_root(self):
  self.reject_time="2028-01-01T00:00:00Z"
  with self.assertRaisesRegex(ValueError,"CURRENT_ROOT_EXPIRED"):self.runit(self.reject_time)
 def test_modified_timestamp_signature(self):
  self.modify("timestamp.json",lambda doc:doc.update(signatures=[]))
  self.reject("SIGNATURE_THRESHOLD_TIMESTAMP")
 def test_modified_snapshot_signature(self):
  self.modify("snapshot.json",lambda doc:doc.update(signatures=[]))
  self.reject("SIGNATURE_THRESHOLD_SNAPSHOT")
 def test_modified_targets_signature(self):
  self.modify("targets.json",lambda doc:doc.update(signatures=[]))
  self.reject("SIGNATURE_THRESHOLD_TARGETS")
 def test_snapshot_version_rejected(self):
  self.modify("snapshot.json",lambda doc:doc["signed"].update(version=1))
  self.reject("SIGNATURE_THRESHOLD_SNAPSHOT|REFERENCE_VERSION_snapshot.json")
 def test_modified_trust_target_bytes(self):
  with (self.folder/"trusted_root.json").open("ab") as f:f.write(b" ")
  self.reject("TARGET_LENGTH")
 def test_missing_trust_target(self):
  (self.folder/"trusted_root.json").unlink()
  with self.assertRaises(FileNotFoundError):self.runit()
 def test_missing_rotation_record(self):
  (self.folder/"13.root.json").unlink()
  with self.assertRaises(FileNotFoundError):self.runit()
 def test_modified_bootstrap(self):
  self.modify("10.root.json",lambda doc:doc["signed"].update(version=999))
  self.reject("BOOTSTRAP_ROOT_VERSION")
 def test_expired_timestamp(self):
  with self.assertRaisesRegex(ValueError,"EXPIRED_TIMESTAMP"):
   self.runit("2026-12-10T00:00:00Z")
 def test_wrong_time_format(self):
  with self.assertRaisesRegex(ValueError,"TIME_FORMAT"):self.runit("tomorrow")
 def test_no_authority_by_self_repin(self):
  result=self.runit()
  self.assertFalse(result["independent_custody_verified"])
  self.assertFalse(result["historical_finality_verified"])
 def test_quarantine_never_elevates(self):
  result=assess(file_root=self.folder/"not-found",evidence=self.folder)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
  self.assertFalse(result["physical_act_allowed"])
if __name__=="__main__":unittest.main()
