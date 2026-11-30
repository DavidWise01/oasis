import copy,json,unittest
from datetime import datetime,timedelta,timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuf_chain import canon,sha,verify,assess

def encode(x):return canon(x).hex()
class Tuf389(unittest.TestCase):
 def setUp(self):
  self.keys={r:Ed25519PrivateKey.generate() for r in ('root','timestamp','snapshot','targets')}
  self.roleids={k:sha(v.public_key().public_bytes_raw()) for k,v in self.keys.items()}
  self.root={'_type':'root','version':2,'expires':'2027-01-01T00:00:00Z',
    'keys':{self.roleids[r]:dict(keytype='ed25519',scheme='ed25519',keyval={'public':key.public_key().public_bytes_raw().hex()}) for r,key in self.keys.items()},
    'roles':{r:{'keyids':[self.roleids[r]],'threshold':1} for r in self.keys}}
  self.target=b'{"mediaType":"application/vnd.dev.sigstore.trustedroot+json","tlogs":[]}'
  self.targets={'_type':'targets','version':2,'expires':'2027-01-01T00:00:00Z','targets':{'trusted_root.json':{'length':len(self.target),'hashes':{'sha256':sha(self.target)}}}}
  self.snapshot={'_type':'snapshot','version':2,'expires':'2027-01-01T00:00:00Z','meta':{}}
  self.timestamp={'_type':'timestamp','version':2,'expires':'2027-01-01T00:00:00Z','meta':{}}
  self.refresh()
 def sign(self,role,doc):return {'signed':doc,'signatures':[{'keyid':self.roleids[role],'sig':self.keys[role].sign(canon(doc)).hex()}]}
 def refresh(self):
  self.snapshot['meta']['targets.json']={'version':self.targets['version'],'length':len(canon(self.sign('targets',self.targets))),'hashes':{'sha256':sha(canon(self.sign('targets',self.targets)))}}
  self.timestamp['meta']['snapshot.json']={'version':self.snapshot['version'],'length':len(canon(self.sign('snapshot',self.snapshot))),'hashes':{'sha256':sha(canon(self.sign('snapshot',self.snapshot)))}}
  self.data={r:encode(self.sign(r,getattr(self,r))) for r in ('root','timestamp','snapshot','targets')}
  self.data['trusted_root_target']=self.target.hex()
  self.pin=sha(bytes.fromhex(self.data['root']))
  self.floor={r:1 for r in ('root','timestamp','snapshot','targets')}
 def check(self):return verify(self.data,self.pin,'2026-11-30T00:00:00Z',self.floor)
 def reject(self,s):
  with self.assertRaisesRegex(ValueError,s):self.check()
 def test_nominal_hold(self):
  x=self.check();self.assertTrue(x['top_level_tuf_signatures_valid_against_pinned_root'])
  self.assertFalse(x['independently_trusted_key_verified'])
 def test_bootstrap_pin(self):self.pin='f'*64;self.reject('BOOTSTRAP_ROOT_CHANGED')
 def test_forged_target(self):self.data['trusted_root_target']=b'wrong'.hex();self.reject('TARGET_LENGTH')
 def test_forged_targets_signature(self):
  self.data['targets']=self.data['targets'][:-2]+'ff';self.reject('HASH_MISMATCH|JSON_INVALID')
 def test_expired_root(self):
  self.root['expires']='2025-01-01T00:00:00Z';self.refresh();self.reject('ROLE_EXPIRED')
 def test_expired_timestamp(self):
  self.timestamp['expires']='2025-01-01T00:00:00Z';self.refresh();self.reject('ROLE_EXPIRED')
 def test_rollback_version(self):self.floor['snapshot']=3;self.reject('ROLLBACK_VERSION')
 def test_metadata_length(self):
  self.timestamp['meta']['snapshot.json']['length']+=1
  self.data['timestamp']=encode(self.sign('timestamp',self.timestamp))
  self.reject('LENGTH_MISMATCH')
 def test_metadata_hash(self):
  self.timestamp['meta']['snapshot.json']['hashes']['sha256']='f'*64
  self.data['timestamp']=encode(self.sign('timestamp',self.timestamp))
  self.reject('HASH_MISMATCH')
 def test_threshold(self):
  self.root['roles']['timestamp']['threshold']=2;self.refresh();self.reject('THRESHOLD')
 def test_wrong_signing_key(self):
  self.keys['timestamp']=Ed25519PrivateKey.generate();self.refresh()
  self.reject('SIGNATURE_THRESHOLD')
 def test_bad_date(self):self.root['expires']='2026-02-30T00:00:00Z';self.refresh();self.reject('INVALID_DATE')
 def test_boolean_version(self):self.snapshot['version']=True;self.refresh();self.reject('VERSION_INVALID')
 def test_missing_target(self):self.targets['targets']={};self.refresh();self.reject('TARGET_MISSING')
 def test_controlled_repin_counterexample(self):
  self.keys={r:Ed25519PrivateKey.generate() for r in self.keys}
  self.roleids={k:sha(v.public_key().public_bytes_raw()) for k,v in self.keys.items()}
  self.root['keys']={self.roleids[r]:dict(keytype='ed25519',scheme='ed25519',keyval={'public':key.public_key().public_bytes_raw().hex()}) for r,key in self.keys.items()}
  self.root['roles']={r:{'keyids':[self.roleids[r]],'threshold':1} for r in self.keys}
  self.refresh();x=self.check();self.assertFalse(x['independent_custody_verified'])
 def test_quarantine(self):self.assertEqual(assess({},self.pin,'2026-11-30T00:00:00Z',self.floor)['classification'],'QUARANTINE_HOLD')
if __name__=='__main__':unittest.main()
