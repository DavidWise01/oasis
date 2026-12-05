import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"535"))
import test_reciprocal535 as predecessor
from witness536 import Witness,Challenge,WitnessLedger,source_state,prefix_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):
 q.put(reg.consume(claims,*inputs,expected_tip=head)["classification"])
class Witness536Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Reciprocal535Tests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.readbacks=[b"SYNTHETIC WITNESS A NOT OFFHOST",b"SYNTHETIC WITNESS B NOT OFFHOST"]
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"witness.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.witnesses=[]
  for i,key in enumerate(self.keys):
   w=Witness("witness-536-"+str(i),"claimed-independent-witness-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.witnesses.append(dataclasses.replace(w,enrollment_sha256=w.enrollment()))
  self.reg=self.open()
 def open(self):
  return WitnessLedger(self.path,self.witnesses,self.f.reg.custodians,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,own=None,peer=None):
  own=self.readbacks if own is None else own
  peer=[own[1],own[0]] if peer is None and len(own)==2 else peer
  return ([self.source,self.source] if sources is None else sources,own,peer)
 def claim(self,i=0,epoch=1,source=None,own=None,peer=None,count=None,**changes):
  if source is None:source=self.source
  if own is None:own=self.readbacks[i]
  if peer is None:peer=self.readbacks[1-i]
  sha,n,tip,disputes=source_state(source,self.reg.custodians,self.reg.custodian_pin,self.reg.original,self.reg.frozen)
  if count is None:count=n
  c=Challenge(self.witnesses[i].identity,"https://claimed-"+str(i)+".example/readback",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["tip"],sha,n,tip,disputes,count,prefix_at(source,count),
   h(own),len(own),h(peer),len(peer),self.reg.pin,self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,inputs=None,count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,inputs[0][i],inputs[1][i],inputs[2][i],count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,count)
  return self.reg.consume(claims,*inputs,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independent_witnesses_authenticated"],0)
  self.assertEqual(r["remote_checkpoints_acquired"],0)
  self.assertFalse(r["offhost_history_immutable"])
  self.assertFalse(r["cross_machine_finality"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_536_REPLAY_HOLD")
 def test_02_local_witness_mirror(self):
  self.check(self.append(),"LOCAL_WITNESS_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_536_REPLAY_HOLD")
 def test_04_checkpoint_highwater(self):
  self.assertEqual(self.append()["retained_highwater"],1)
 def test_05_new_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_WITNESS_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_06_replay_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_536_CHALLENGE_HOLD")
 def test_07_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_536_CHALLENGE_HOLD")
 def test_08_reuse_nonce(self):
  self.append();c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_536_CHALLENGE_HOLD")
 def test_09_duplicate_witness(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_536_WITNESSES_REQUIRED_HOLD")
 def test_10_alias_endpoint(self):
  c=self.pair();c[1]=self.claim(1,claimed_readback_uri=c[0].claimed_readback_uri)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_536_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"fake")
  self.check(self.append(c),"TWO_SIGNED_536_CHALLENGES_REQUIRED_HOLD")
 def test_12_wrong_original_pin(self):
  c=self.pair();c[0]=self.claim(0,original_zip_pin=h(b"bad"))
  self.check(self.append(c),"TWO_SIGNED_536_CHALLENGES_REQUIRED_HOLD")
 def test_13_wrong_witness_enrollment(self):
  c=self.pair();c[0]=self.claim(0,witness_set_pin=h(b"bad"))
  self.check(self.append(c),"TWO_SIGNED_536_CHALLENGES_REQUIRED_HOLD")
 def test_14_signed_parent_fork(self):
  c=self.pair();c[0]=self.claim(0,parent=h(b"bad"))
  self.check(self.append(c),"SIGNED_536_PARENT_FORK_HOLD")
 def test_15_missing_expected_tip(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_tip=None),"536_EXPECTED_TIP_REQUIRED_HOLD")
 def test_16_stale_expected_tip(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_tip=ZERO),"STALE_536_EXPECTED_TIP_HOLD")
 def test_17_source_digest_fork(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_536_EVIDENCE_FORK_HOLD")
 def test_18_source_count_fork(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(c),"SIGNED_536_EVIDENCE_FORK_HOLD")
 def test_19_checkpoint_digest_fork(self):
  c=self.pair();c[0]=self.claim(0,checkpoint_tip=h(b"bad"))
  self.check(self.append(c),"SIGNED_536_PREFIX_FORK_HOLD")
 def test_20_own_readback_digest_fork(self):
  c=self.pair();c[0]=self.claim(0,own_readback_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_536_EVIDENCE_FORK_HOLD")
 def test_21_peer_readback_digest_fork(self):
  c=self.pair();c[0]=self.claim(0,peer_readback_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_536_EVIDENCE_FORK_HOLD")
 def test_22_cross_readback_mismatch(self):
  c=self.pair();c[0]=self.claim(0,peer=b"WRONG PEER")
  i=self.inputs(peer=[b"WRONG PEER",self.readbacks[0]])
  self.check(self.append(c,i),"536_CROSS_READBACK_FORK_HOLD")
 def test_23_signed_source_dispute(self):
  old=self.source;self.f.append(epoch=2);new=self.f.path.read_bytes()
  self.check(self.append(inputs=self.inputs(sources=[old,new])),"RETAINED_536_DISPUTE_HOLD")
 def test_24_dispute_after_restart(self):
  old=self.source;self.f.append(epoch=2);new=self.f.path.read_bytes()
  self.append(inputs=self.inputs(sources=[old,new]))
  self.check(self.open().inspect(),"RETAINED_536_DISPUTE_HOLD")
 def test_25_dispute_after_mirror(self):
  old=self.source;self.f.append(epoch=2);new=self.f.path.read_bytes()
  self.append(inputs=self.inputs(sources=[old,new]));self.source=new
  self.append(epoch=2);self.check(self.reg.inspect(),"RETAINED_536_DISPUTE_HOLD")
 def test_26_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_WITNESS_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_27_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();i=self.inputs(sources=[old,old])
  self.check(self.append(claims=self.pair(2,i),inputs=i),"536_HISTORICAL_HIGHWATER_ROLLBACK_HOLD")
 def test_28_corrupt_source(self):
  i=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=i),"INVALID_SIGNED_535_ANCESTRY_HOLD")
 def test_29_missing_readback(self):
  i=list(self.inputs());i[2]=[self.readbacks[1]]
  self.check(self.reg.consume(self.pair(),*i,expected_tip=ZERO),"TWO_EXACT_536_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_30_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_536_JOURNAL_HOLD")
 def test_31_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_536_JOURNAL_HOLD")
 def test_32_digest_tamper(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"536_DIGEST_FORK_HOLD")
 def test_33_no_historical_repair(self):
  c=self.pair();i=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(c,*i,expected_tip=ZERO),"CORRUPTED_536_JOURNAL_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_34_missing_storage(self):
  r=WitnessLedger(self.path.parent/"missing"/"journal",self.witnesses,self.reg.custodians,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"536_STORAGE_OR_INPUT_HOLD")
 def test_35_cloned_witness_key(self):
  w=dataclasses.replace(self.witnesses[1],public_key=self.witnesses[0].public_key,enrollment_sha256="")
  w=dataclasses.replace(w,enrollment_sha256=w.enrollment())
  with self.assertRaises(ValueError):
   WitnessLedger(self.path,[self.witnesses[0],w],self.reg.custodians,
    original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_36_deterministic_restart(self):
  self.append();self.assertEqual(self.reg.inspect(),self.open().inspect())
 def test_37_cross_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  c=self.pair();inputs=self.inputs();tip=self.reg.inspect()["tip"]
  a=ctx.Process(target=race,args=(self.reg,c,inputs,tip,q))
  b=ctx.Process(target=race,args=(self.reg,c,inputs,tip,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_WITNESS_MIRROR_CUSTODY_UNPROVEN_HOLD","STALE_536_EXPECTED_TIP_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
