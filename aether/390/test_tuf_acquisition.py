import json,os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from tuf_acquisition import acquire,assess,sha,verify_bootstrap,HOLD,TARGET

ROOT=json.dumps({"signed":{"_type":"root","version":10},"signatures":[]},sort_keys=True).encode()
TARGET_BYTES=json.dumps({"mediaType":"application/vnd.dev.sigstore.trustedroot+json","tlogs":[]}).encode()
class MockUpdater:
 def __init__(self,**kwargs):
  self.config=kwargs;self.refreshed=False
 def refresh(self):self.refreshed=True
 def get_targetinfo(self,name):
  assert self.refreshed and name==TARGET
  return SimpleNamespace(hashes={"sha256":sha(TARGET_BYTES)},length=len(TARGET_BYTES))
 def download_target(self,info):
  path=Path(self.config["target_dir"])/TARGET
  path.write_bytes(TARGET_BYTES)
  return str(path)
class TufAcquisition390(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.folder=Path(self.tmp.name)
  self.pin=sha(ROOT)
 def runit(self,factory=MockUpdater,root=ROOT,pin=None):
  return acquire(root,self.pin if pin is None else pin,self.folder,updater_factory=factory)
 def test_valid_mock_hold(self):
  out=self.runit()
  self.assertEqual(out["classification"],"INJECTED_TUF_CLIENT_HOLD")
  self.assertFalse(out["tuf_client_executed"])
  self.assertFalse(out["independent_custody_verified"])
 def test_exact_bootstrap_digest(self):
  self.assertEqual(verify_bootstrap(ROOT,self.pin),self.pin)
 def test_modified_root(self):
  with self.assertRaisesRegex(ValueError,"BOOTSTRAP_PIN_CHANGED"):
   self.runit(root=ROOT+b" ")
 def test_forged_pin(self):
  with self.assertRaisesRegex(ValueError,"BOOTSTRAP_PIN_CHANGED"):
   self.runit(pin="f"*64)
 def test_empty_root(self):
  with self.assertRaisesRegex(ValueError,"ROOT_BOUND"):
   self.runit(root=b"")
 def test_root_wrong_schema(self):
  raw=b'{"signed":{"_type":"targets"},"signatures":[]}'
  with self.assertRaisesRegex(ValueError,"ROOT_SCHEMA"):
   self.runit(root=raw,pin=sha(raw))
 def test_root_invalid_json(self):
  with self.assertRaisesRegex(ValueError,"ROOT_JSON_INVALID"):
   self.runit(root=b"not-json",pin=sha(b"not-json"))
 def test_missing_target(self):
  class Missing(MockUpdater):
   def get_targetinfo(self,name):return None
  with self.assertRaisesRegex(ValueError,"TARGET_NOT_FOUND"):self.runit(factory=Missing)
 def test_tampered_target(self):
  class WrongHash(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(hashes={"sha256":"f"*64},length=len(TARGET_BYTES))
  with self.assertRaisesRegex(ValueError,"TARGET_HASH_MISMATCH"):self.runit(factory=WrongHash)
 def test_wrong_length(self):
  class WrongLength(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(hashes={"sha256":sha(TARGET_BYTES)},length=len(TARGET_BYTES)+1)
  with self.assertRaisesRegex(ValueError,"TARGET_LENGTH_MISMATCH"):self.runit(factory=WrongLength)
 def test_target_path_escape(self):
  class Escape(MockUpdater):
   def download_target(self,info):
    path=Path(self.config["target_dir"]).parent/"forged.json"
    path.write_bytes(TARGET_BYTES);return str(path)
  with self.assertRaisesRegex(ValueError,"TARGET_PATH_ESCAPE"):self.runit(factory=Escape)
 def test_target_not_json(self):
  class Invalid(MockUpdater):
   def get_targetinfo(self,name):return SimpleNamespace(hashes={"sha256":sha(b"garbage")},length=7)
   def download_target(self,info):
    p=Path(self.config["target_dir"])/TARGET;p.write_bytes(b"garbage");return str(p)
  with self.assertRaisesRegex(ValueError,"TARGET_JSON_INVALID"):self.runit(factory=Invalid)
 def test_missing_dependency_closed(self):
  # Fail-closed outcome regardless of whether the maintained package is installed.
  result=assess(b"",self.pin,self.folder)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
  self.assertFalse(result["physical_act_allowed"])
 def test_endpoint_fixed(self):
  class Capture(MockUpdater):
   def __init__(self,**kwargs):
    super().__init__(**kwargs)
    self.assert_url=kwargs["metadata_base_url"]
    assert self.assert_url=="https://tuf-repo-cdn.sigstore.dev/"
  self.runit(factory=Capture)
 def test_full_repin_counterexample(self):
  alt=json.dumps({"signed":{"_type":"root","version":999},"signatures":[]}).encode()
  out=self.runit(root=alt,pin=sha(alt))
  self.assertEqual(out["classification"],"INJECTED_TUF_CLIENT_HOLD")
  self.assertFalse(out["historical_finality_verified"])
if __name__=="__main__":unittest.main()
