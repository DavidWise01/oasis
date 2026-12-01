import hashlib,json,sys,tempfile,types,unittest
from pathlib import Path
import unified_qualification as q

class Qualification398(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.base=Path(tmp.name)
  self.paths={'root':self.base/'393/evidence/sigstore-root-history-10.json',
   'target1':self.base/'397/evidence/trusted_root.json',
   'target2':self.base/'396/evidence/sigstore-trusted-root-observed.json',
   'checkpoint':self.base/'395/evidence/rekor-v1-observed-20261130.json'}
  self.raw={'root':b'old-root-v10','target1':b'{"tlogs":[]}',
   'target2':b'{"tlogs":[]}','checkpoint':b'checkpoint'}
  for k,p in self.paths.items():p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(self.raw[k])
  self.original=sys.modules.get('bootstrap_preflight')
  sys.modules['bootstrap_preflight']=types.SimpleNamespace(KNOWN_GIT_BLOB='synthetic',
   git_blob=lambda raw:'synthetic' if raw==self.raw['root'] else 'changed')
  self.addCleanup(self.reset)
  self.mock_tuf=lambda **_:{'classification':'PUBLISHED_TUF_CHAIN_SIGNATURES_VALID_HOLD',
   'root_rotation_signatures_valid':True,'top_level_role_signatures_valid':True,
   'published_target_authenticated_to_candidate_root':True,
   'root_versions':[10,11,12,13,14,15,16],
   'target_sha256':q.sha(self.raw['target1'])}
  self.mock_rekor=lambda *args:{'classification':'REAL_REKOR_SIGNATURE_VALID_HOLD',
   'cryptographic_signature_valid_against_published_key':True,
   'checkpoint_sha256':q.sha(self.raw['checkpoint']),
   'published_key_sha256':q.sha(self.raw['target1']),
   'tree_id':'1193050959916656506','tree_size':4068928388,'merkle_root':'a'*64}
 def reset(self):
  if self.original is None:sys.modules.pop('bootstrap_preflight',None)
  else:sys.modules['bootstrap_preflight']=self.original
 def go(self):
  return q.qualify(self.base,tuf_checker=self.mock_tuf,rekor_checker=self.mock_rekor)
 def reject(self,reason):
  with self.assertRaisesRegex(ValueError,reason):self.go()
 def test_synthetic_handoff_still_hold(self):
  result=self.go()
  self.assertEqual(result['classification'],'SIMULATED_UNIFIED_QUALIFICATION_HOLD')
  self.assertFalse(result['independent_custody_verified'])
  self.assertFalse(result['checks']['real_maintained_tuf_updater_executed'])
 def test_both_target_files_bound(self):
  self.paths['target2'].write_bytes(b'tampered')
  self.reject('TRUST_TARGET_REPOSITORY_FORK')
 def test_bootstrap_source_fork(self):
  self.paths['root'].write_bytes(b'fake-root')
  self.reject('INITIAL_ROOT_SOURCE_FORK')
 def test_failed_tuf_chain(self):
  orig=self.mock_tuf
  self.mock_tuf=lambda **_:{**orig(),'root_rotation_signatures_valid':False}
  self.reject('TUF_CHAIN_NOT_VERIFIED')
 def test_forged_tuf_result(self):
  orig=self.mock_tuf;self.mock_tuf=lambda **_:{**orig(),'classification':'PASS'}
  self.reject('TUF_CHAIN_NOT_VERIFIED')
 def test_missing_rotation(self):
  orig=self.mock_tuf;self.mock_tuf=lambda **_:{**orig(),'root_versions':[10,16]}
  self.reject('TUF_ROOT_SEQUENCE_CHANGED')
 def test_mismatched_tuf_target(self):
  orig=self.mock_tuf;self.mock_tuf=lambda **_:{**orig(),'target_sha256':'f'*64}
  self.reject('TUF_TARGET_DIGEST_FORK')
 def test_failed_rekor_signature(self):
  orig=self.mock_rekor
  self.mock_rekor=lambda *a:{**orig(),'cryptographic_signature_valid_against_published_key':False}
  self.reject('REKOR_SIGNATURE_NOT_VERIFIED')
 def test_false_rekor_classification(self):
  orig=self.mock_rekor;self.mock_rekor=lambda *a:{**orig(),'classification':'PASS'}
  self.reject('REKOR_SIGNATURE_NOT_VERIFIED')
 def test_wrong_checkpoint_digest(self):
  orig=self.mock_rekor;self.mock_rekor=lambda *a:{**orig(),'checkpoint_sha256':'f'*64}
  self.reject('CHECKPOINT_DIGEST_FORK')
 def test_wrong_rekor_key_target(self):
  orig=self.mock_rekor;self.mock_rekor=lambda *a:{**orig(),'published_key_sha256':'f'*64}
  self.reject('REKOR_KEY_TARGET_FORK')
 def test_replaced_tree_id(self):
  orig=self.mock_rekor;self.mock_rekor=lambda *a:{**orig(),'tree_id':'replaced'}
  self.reject('RECORDED_CHECKPOINT_IDENTITY_CHANGED')
 def test_replaced_tree_size(self):
  orig=self.mock_rekor;self.mock_rekor=lambda *a:{**orig(),'tree_size':999}
  self.reject('RECORDED_CHECKPOINT_IDENTITY_CHANGED')
 def test_missing_evidence(self):
  self.paths['checkpoint'].unlink()
  out=q.assess(self.base,tuf_checker=self.mock_tuf,rekor_checker=self.mock_rekor)
  self.assertEqual(out['classification'],'QUARANTINE_HOLD')
  self.assertFalse(out['physical_act_allowed'])
 def test_symlink_evidence_rejected(self):
  p=self.paths['target2'];p.unlink();p.symlink_to(self.paths['target1'])
  self.reject('SYMLINK_FILE_REJECTED')
 def test_write_once_report_readback(self):
  path=self.base/'results/report.json';out=q.write_new_report(self.go(),path)
  self.assertEqual(out['report_sha256'],q.sha(path.read_bytes()))
  with self.assertRaises(FileExistsError):q.write_new_report(self.go(),path)
 def test_forbidden_report_promotion(self):
  with self.assertRaisesRegex(ValueError,'UNSAFE_REPORT'):
   q.write_new_report({'operational_authority':'PASS','physical_act_allowed':True},self.base/'report.json')
 def test_report_symlink_denied(self):
  path=self.base/'report.json';path.symlink_to(self.paths['root'])
  with self.assertRaisesRegex(ValueError,'REPORT_SYMLINK'):q.write_new_report(self.go(),path)
 def test_digest_determinism(self):
  a=q.canonical(self.go());b=q.canonical(self.go())
  self.assertEqual(a,b);self.assertEqual(q.sha(a),hashlib.sha256(b).hexdigest())
 def test_quarantine_preserves_historical_hold(self):
  self.paths['root'].unlink()
  out=q.assess(self.base,tuf_checker=self.mock_tuf,rekor_checker=self.mock_rekor)
  self.assertFalse(out['historical_finality_verified'])
  self.assertFalse(out['initial_tuf_root_independently_authenticated'])
if __name__=='__main__':unittest.main()
