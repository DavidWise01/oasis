import base64,json,unittest
from rekor_v1 import acquire,assess,verify_raw
def checkpoint(tree_id='1193050959916656506',size=4067269612,root=bytes.fromhex('74'*32)):
 note=f'rekor.sigstore.dev - {tree_id}\n{size}\n{base64.b64encode(root).decode()}\n\n— rekor.sigstore.dev '+base64.b64encode(b'claimed-signature').decode()+'\n'
 return dict(treeID=tree_id,treeSize=size,rootHash=root.hex(),signedTreeHead=note)
class Rekor387(unittest.TestCase):
 def setUp(self):
  self.obj=dict(checkpoint(),inactiveShards=[checkpoint('2605736670972794746',117740831,bytes.fromhex('ab'*32))])
 def raw(self):return json.dumps(self.obj,separators=(',',':')).encode()
 def check(self):return verify_raw(self.raw())
 def fail(self,code):
  with self.assertRaisesRegex(ValueError,code):self.check()
 def test_nominal_hold(self):
  r=self.check()
  self.assertEqual(r['active_checkpoint']['tree_size'],4067269612)
  self.assertFalse(r['signed_note_cryptographically_verified'])
  self.assertFalse(r['independent_custody_verified'])
 def test_no_network_default(self):self.assertEqual(acquire()['classification'],'NOT_ATTEMPTED_HOLD')
 def test_injected_capture(self):self.assertEqual(acquire(self.raw)['classification'],'REKOR_PUBLIC_RESPONSE_STRUCTURAL_HOLD')
 def test_wrong_body_pin(self):
  with self.assertRaisesRegex(ValueError,'BODY_PIN_CHANGED'):verify_raw(self.raw(),'f'*64)
 def test_right_body_pin(self):
  import hashlib
  self.assertTrue(verify_raw(self.raw(),hashlib.sha256(self.raw()).hexdigest())['active_checkpoint'])
 def test_wrong_root(self):
  self.obj['rootHash']='f'*64;self.fail('NOTE_ROOT_MISMATCH')
 def test_wrong_tree_size(self):
  self.obj['treeSize']=4;self.fail('NOTE_TREE_SIZE')
 def test_wrong_tree_id(self):
  self.obj['treeID']='22';self.fail('NOTE_ORIGIN')
 def test_wrong_origin(self):
  self.obj['signedTreeHead']=self.obj['signedTreeHead'].replace('rekor.sigstore.dev - ','fake.log - ',1)
  self.fail('NOTE_ORIGIN')
 def test_missing_signature(self):
  self.obj['signedTreeHead']=self.obj['signedTreeHead'].split('—')[0]
  self.fail('NOTE_ORIGIN|NOTE_SIGNATURE_LINE')
 def test_bad_base64(self):
  self.obj['signedTreeHead']=self.obj['signedTreeHead'].replace(base64.b64encode(bytes.fromhex('74'*32)).decode(),'!!!!!!')
  self.fail('BASE64_NONCANONICAL|BASE64_INVALID')
 def test_duplicate_inactive_tree(self):
  self.obj['inactiveShards'][0]['treeID']=self.obj['treeID']
  self.fail('NOTE_ORIGIN|DUPLICATE_TREE_ID')
 def test_extra_field(self):
  self.obj['injected']=True;self.fail('RESPONSE_SCHEMA')
 def test_negative_size(self):
  self.obj['treeSize']=-1;self.fail('TREE_SIZE')
 def test_boolean_size(self):
  self.obj['treeSize']=True;self.fail('TREE_SIZE')
 def test_missing_shards(self):
  del self.obj['inactiveShards'];self.fail('RESPONSE_SCHEMA')
 def test_big_body(self):
  with self.assertRaisesRegex(ValueError,'BODY_BOUND'):verify_raw(b'X'*16385)
 def test_malformed_json(self):self.assertEqual(assess(b'{')['classification'],'QUARANTINE_HOLD')
 def test_all_input_repin_not_trust(self):
  self.obj=dict(checkpoint('88888',3,b'X'*32),inactiveShards=[])
  import hashlib
  r=verify_raw(self.raw(),hashlib.sha256(self.raw()).hexdigest())
  self.assertFalse(r['independently_trusted_key_verified'])
  self.assertFalse(r['historical_finality_verified'])
 def test_no_trust_flag_injected(self):
  self.obj['independent_custody_verified']=True;self.fail('RESPONSE_SCHEMA')
if __name__=='__main__':unittest.main()
