import json,unittest
from bootstrap_preflight import assess,git_blob,inspect_root,qualify,sha256,KNOWN_GIT_BLOB

def fixture():
 return json.dumps({"signed":{"_type":"root","version":10,"keys":{"abc":{"keytype":"ed25519"}},
  "roles":{"root":{"keyids":["abc"],"threshold":1}}},
  "signatures":[{"keyid":"abc","sig":"00"}]},sort_keys=True).encode()
class Bootstrap393(unittest.TestCase):
 def setUp(self):
  self.raw=fixture();self.blob=git_blob(self.raw)
  self.source={"repository":"sigstore/root-signing",
   "path":"metadata/root_history/10.root.json",
   "git_blob_sha1":KNOWN_GIT_BLOB,
   "capture_mode":"GITHUB_CONTENTS_API_OBSERVATION"}
 def test_fixture_digest(self):
  self.assertEqual(inspect_root(self.raw,self.blob)["raw_sha256"],sha256(self.raw))
 def test_fixture_version(self):
  self.assertEqual(inspect_root(self.raw,self.blob)["root_version"],10)
 def test_changed_bytes(self):
  with self.assertRaisesRegex(ValueError,"ROOT_SOURCE_BLOB_CHANGED"):
   inspect_root(self.raw+b" ",self.blob)
 def test_bad_blob_format(self):
  with self.assertRaisesRegex(ValueError,"BLOB_ID_FORMAT"):
   inspect_root(self.raw,"x")
 def test_missing_signature(self):
  candidate=json.loads(self.raw);candidate.pop("signatures")
  raw=json.dumps(candidate).encode()
  with self.assertRaisesRegex(ValueError,"ROOT_ENVELOPE_SCHEMA"):
   inspect_root(raw,git_blob(raw))
 def test_wrong_role(self):
  candidate=json.loads(self.raw);candidate["signed"]["_type"]="targets"
  raw=json.dumps(candidate).encode()
  with self.assertRaisesRegex(ValueError,"ROOT_ROLE"):
   inspect_root(raw,git_blob(raw))
 def test_bad_threshold(self):
  candidate=json.loads(self.raw);candidate["signed"]["roles"]["root"]["threshold"]=2
  raw=json.dumps(candidate).encode()
  with self.assertRaisesRegex(ValueError,"ROOT_THRESHOLD"):
   inspect_root(raw,git_blob(raw))
 def test_unknown_key(self):
  candidate=json.loads(self.raw);candidate["signed"]["roles"]["root"]["keyids"]=["unknown"]
  raw=json.dumps(candidate).encode()
  with self.assertRaisesRegex(ValueError,"UNKNOWN_ROOT_KEY"):
   inspect_root(raw,git_blob(raw))
 def test_boolean_version(self):
  candidate=json.loads(self.raw);candidate["signed"]["version"]=True
  raw=json.dumps(candidate).encode()
  with self.assertRaisesRegex(ValueError,"ROOT_VERSION"):
   inspect_root(raw,git_blob(raw))
 def test_wrong_repository(self):
  self.source["repository"]="controller/root"
  with self.assertRaisesRegex(ValueError,"SOURCE_IDENTITY_CHANGED"):
   qualify(self.raw,self.source)
 def test_wrong_capture_mode(self):
  self.source["capture_mode"]="INDEPENDENT_VERIFIED"
  with self.assertRaisesRegex(ValueError,"SOURCE_MODE"):
   qualify(self.raw,self.source)
 def test_changed_source_blob(self):
  self.source["git_blob_sha1"]="f"*40
  with self.assertRaisesRegex(ValueError,"KNOWN_BLOB_PIN_CHANGED"):
   qualify(self.raw,self.source)
 def test_oversized(self):
  with self.assertRaisesRegex(ValueError,"ROOT_BYTE_BOUND"):
   inspect_root(b"x"*131073,"f"*40)
 def test_malformed_json(self):
  with self.assertRaisesRegex(ValueError,"ROOT_JSON_INVALID"):
   inspect_root(b"not-json",git_blob(b"not-json"))
 def test_unknown_field(self):
  candidate=json.loads(self.raw);candidate["authority"]="PASS"
  raw=json.dumps(candidate).encode()
  with self.assertRaisesRegex(ValueError,"ROOT_ENVELOPE_SCHEMA"):
   inspect_root(raw,git_blob(raw))
 def test_quarantine_never_elevates(self):
  result=assess(self.raw,self.source)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
  self.assertFalse(result["physical_act_allowed"])
  self.assertFalse(result["independent_custody_verified"])
if __name__=="__main__":unittest.main()
