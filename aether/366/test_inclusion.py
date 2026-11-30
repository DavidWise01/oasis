import base64,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from inclusion import canon,sha,root,proof,verify_inclusion,verify,assess
class Inclusion366(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.leaves=['%064x'%i for i in range(1,8)]
  self.index=4;self.history=self.leaves[self.index]
  self.ck=self.sign(self.leaves)
  self.pin=sha(self.ck)
  self.plan={'schema':'AETHER-366/pinned-inclusion-v1','log_id':'synthetic-366',
   'log_public_pem':pem,'log_key_sha256':hashlib.sha256(pem.encode()).hexdigest(),
   'checkpoint_sha256':self.pin,'observer_ids':['observer-a','observer-b','observer-c']}
  self.plan_pin=sha(self.plan);self.siblings=proof(self.leaves,self.index)
  self.observers=[{'observer_id':w,'checkpoint_sha256':self.pin,'history_sha256':self.history,'leaf_index':self.index} for w in self.plan['observer_ids']]
 def sign(self,leaves):
  body={'schema':'AETHER-365/checkpoint-v1','log_id':'synthetic-366',
    'size':len(leaves),'root':root(leaves).hex(),'issued_utc_claim':'2026-11-30T07:00:00Z'}
  return {**body,'signature_b64':base64.b64encode(self.key.sign(canon(body))).decode()}
 def check(self):return verify(self.plan,self.plan_pin,self.ck,self.pin,self.history,self.index,self.siblings,self.observers)
 def reject(self,reason):
  with self.assertRaisesRegex(ValueError,reason):self.check()
 def test_valid_still_hold(self):
  a=self.check();self.assertTrue(a['synthetic_inclusion_valid']);self.assertFalse(a['independent_custody_verified']);self.assertEqual(a['operational_authority'],'HOLD')
 def test_all_indices_all_sizes(self):
  for n in range(1,65):
   leaves=['%064x'%i for i in range(n)]
   for i in range(n):self.assertTrue(verify_inclusion(leaves[i],i,n,proof(leaves,i),root(leaves).hex()))
 def test_modified_leaf(self):
  self.history='f'*64;self.reject('INCLUSION_MISMATCH')
 def test_modified_sibling(self):
  self.siblings[-1]='f'*64;self.reject('INCLUSION_MISMATCH')
 def test_truncated_proof(self):
  self.siblings.pop();self.reject('PROOF_TOO_SHORT')
 def test_extra_sibling(self):
  self.siblings.append('f'*64);self.reject('PROOF_TOO_LONG')
 def test_bad_index(self):
  self.index=-1;self.reject('INDEX_OR_SIZE')
 def test_index_boolean(self):
  self.index=True;self.reject('INDEX_OR_SIZE')
 def test_root_tamper(self):
  self.ck['root']='f'*64;self.reject('CHECKPOINT_SIGNATURE_INVALID')
 def test_signature_tamper(self):
  self.ck['signature_b64']='!!';self.reject('CHECKPOINT_SIGNATURE_INVALID')
 def test_external_pin_changed(self):
  self.pin='f'*64;self.reject('EXTERNAL_CHECKPOINT_PIN_CHANGED')
 def test_plan_pin_changed(self):
  self.plan_pin='f'*64;self.reject('PLAN_PIN_CHANGED')
 def test_log_key_pin_changed(self):
  self.plan['log_key_sha256']='f'*64;self.plan_pin=sha(self.plan);self.reject('KEY_PIN_CHANGED')
 def test_log_identity_changed(self):
  self.ck['log_id']='attacker';self.reject('LOG_ID_CHANGED')
 def test_observer_conflict(self):
  self.observers[-1]['checkpoint_sha256']='f'*64;self.reject('OBSERVER_CONFLICT')
 def test_duplicate_observer(self):
  self.observers[-1]['observer_id']='observer-a';self.reject('OBSERVER_REUSE')
 def test_missing_observer(self):
  self.observers.pop();self.reject('OBSERVER_COUNT')
 def test_observer_index_bool(self):
  self.observers[0]['leaf_index']=True;self.reject('OBSERVER_CONFLICT')
 def test_full_controller_repin_counterexample(self):
  leaves=['%064x'%i for i in range(100,107)]
  self.leaves=leaves;self.history=leaves[self.index];self.ck=self.sign(leaves)
  self.pin=sha(self.ck);self.plan['checkpoint_sha256']=self.pin;self.plan_pin=sha(self.plan)
  self.siblings=proof(leaves,self.index)
  for o in self.observers:o['checkpoint_sha256']=self.pin;o['history_sha256']=self.history
  a=self.check();self.assertTrue(a['synthetic_inclusion_valid']);self.assertFalse(a['historical_finality_verified'])
 def test_assess_quarantine(self):
  a=assess({},self.plan_pin,self.ck,self.pin,self.history,self.index,self.siblings,self.observers)
  self.assertEqual(a['classification'],'QUARANTINE_HOLD');self.assertFalse(a['physical_act_allowed'])
if __name__=='__main__':unittest.main()
