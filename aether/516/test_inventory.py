import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"515"))
import test_envelope as fixture515
import importlib.util
_spec=importlib.util.spec_from_file_location("aether516_operator_inventory",Path(__file__).with_name("inventory.py"))
_mod=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=_mod
_spec.loader.exec_module(_mod)
Operator,Attestation,Inventory=_mod.Operator,_mod.Attestation,_mod.Inventory
state,canonical,ZERO=_mod.state,_mod.canonical,_mod.ZERO
# AETHER-507's historical fixture imports the generic "test_inventory" name.
# unittest discovery owns that name in 516, so bind the old fixture exactly.
import test_challenge as _fixture507
_hist_spec=importlib.util.spec_from_file_location(
 "aether506_historical_fixture",Path(__file__).resolve().parents[1]/"506"/"test_inventory.py")
_historical=importlib.util.module_from_spec(_hist_spec)
sys.modules[_hist_spec.name]=_historical
_hist_spec.loader.exec_module(_historical)
_fixture507.fixtures=_historical
# AETHER-512 already isolated the original AETHER-505 fixture.
if "aether505_source_fixture" in sys.modules:
 _historical.source_fixtures=sys.modules["aether505_source_fixture"]
def h(s):return hashlib.sha256(s.encode()).hexdigest()
class OperatorTests(unittest.TestCase):
 def setUp(self):
  f=fixture515.EnvelopeTests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append()
  self.source=f.path.read_bytes()
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"operator-inventory.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.ops=[]
  for i,key in enumerate(self.keys):
   op=Operator("external-operator-"+str(i),"claimed-administration-"+str(i),
    "external-operator-key-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.ops.append(dataclasses.replace(op,enrollment_sha256=op.enrollment()))
  self.reg=self.open()
 def open(self):
  return Inventory(self.path,self.ops,self.f.f.f.keep,
    original_sha256=self.f.registry.original,frozen_sha256=self.f.registry.frozen)
 def attestation(self,i=0,epoch=1,source=None,**changes):
  if source is None:source=self.source
  s=state(source,self.f.f.f.keep,self.reg.original,self.reg.frozen)
  op=self.ops[i];keeper=self.f.f.f.keep[i]
  a=Attestation(op.identity,op.key_id,"claimed-keeper-"+str(i)+".example",epoch,
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   "session-"+str(i)+"-"+str(epoch)+"-abcdefgh",
   keeper.identity,s[0],s[1],s[2],s[3],s[4],s[5][keeper.identity],
   self.reg.original,self.reg.frozen,b"")
  a=dataclasses.replace(a,**changes)
  return dataclasses.replace(a,signature=self.keys[i].sign(canonical(a.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.attestation(i,epoch,copies[i]) for i in range(2)]
 def record(self,claims=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(epoch,copies)
  return self.reg.record(claims,copies,expected_tip=self.reg.inspect()["head"])
 def grow(self):
  self.f.append(epoch=2)
  self.source=self.f.path.read_bytes()
 def check(self,r,expected):
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD")
  self.assertFalse(r["operator_independence_verified"])
  self.assertFalse(r["independent_anchor_verified"])
  self.assertEqual(r["live_external_acquisitions"],0)
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_OPERATOR_INVENTORY_REPLAY_HOLD")
 def test_02_signed_local_parity(self):
  self.assertEqual(self.check(self.record(),"SYNTHETIC_OPERATOR_PARITY_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart_replay(self):
  result=self.record()
  self.check(self.open().inspect(expected_tip=result["head"]),"LOCAL_OPERATOR_INVENTORY_REPLAY_HOLD")
 def test_04_historical_growth(self):
  self.record();self.grow()
  self.assertEqual(self.check(self.record(epoch=2),"SYNTHETIC_OPERATOR_PARITY_CUSTODY_UNPROVEN_HOLD")["records"],2)
 def test_05_epoch_replay(self):
  self.record();self.check(self.record(),"ALIASED_OR_REPLAYED_OPERATOR_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.record(epoch=2)
  self.check(self.record(epoch=1),"ALIASED_OR_REPLAYED_OPERATOR_CHALLENGE_HOLD")
 def test_07_reused_nonce_new_epoch(self):
  self.record()
  c=self.pair(2);c[0]=self.attestation(0,2,nonce=self.attestation(0).nonce)
  self.check(self.record(c),"ALIASED_OR_REPLAYED_OPERATOR_CHALLENGE_HOLD")
 def test_08_reused_session_after_restart(self):
  self.record();self.reg=self.open()
  c=self.pair(2);c[0]=self.attestation(0,2,session=self.attestation(0).session)
  self.check(self.record(c),"ALIASED_OR_REPLAYED_OPERATOR_CHALLENGE_HOLD")
 def test_09_duplicate_operator(self):
  self.check(self.record([self.attestation(),self.attestation()]),"TWO_DISTINCT_OPERATORS_REQUIRED_HOLD")
 def test_10_mirrored_endpoint_label(self):
  c=self.pair();c[1]=self.attestation(1,claimed_endpoint=c[0].claimed_endpoint)
  self.check(self.record(c),"ALIASED_OR_REPLAYED_OPERATOR_CHALLENGE_HOLD")
 def test_11_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"invalid")
  self.check(self.record(c),"TWO_SIGNED_OPERATOR_ATTESTATIONS_REQUIRED_HOLD")
 def test_12_substituted_original_zip(self):
  c=self.pair();c[0]=self.attestation(0,original_sha256=h("substitute"))
  self.check(self.record(c),"TWO_SIGNED_OPERATOR_ATTESTATIONS_REQUIRED_HOLD")
 def test_13_substituted_frozen_head(self):
  c=self.pair();c[0]=self.attestation(0,frozen_sha256=h("substitute"))
  self.check(self.record(c),"TWO_SIGNED_OPERATOR_ATTESTATIONS_REQUIRED_HOLD")
 def test_14_unrecognized_keeper(self):
  c=self.pair();c[0]=self.attestation(0,keeper_id="unknown-keeper")
  self.check(self.record(c),"UNRECOGNIZED_HISTORICAL_KEEPER_HOLD")
 def test_15_wrong_source_hash(self):
  c=self.pair();c[0]=self.attestation(0,source_sha256=h("wrong"))
  self.check(self.record(c),"SIGNED_OPERATOR_SOURCE_MISMATCH_HOLD")
 def test_16_wrong_source_length(self):
  c=self.pair();c[0]=self.attestation(0,source_length=1)
  self.check(self.record(c),"SIGNED_OPERATOR_SOURCE_MISMATCH_HOLD")
 def test_17_wrong_source_tip(self):
  c=self.pair();c[0]=self.attestation(0,source_head=h("wrong"))
  self.check(self.record(c),"SIGNED_OPERATOR_SOURCE_MISMATCH_HOLD")
 def test_18_wrong_keeper_epoch(self):
  c=self.pair();c[0]=self.attestation(0,inherited_keeper_epoch=9)
  self.check(self.record(c),"SIGNED_OPERATOR_SOURCE_MISMATCH_HOLD")
 def test_19_wrong_dispute_counter(self):
  c=self.pair();c[0]=self.attestation(0,source_disputes=8)
  self.check(self.record(c),"SIGNED_OPERATOR_SOURCE_MISMATCH_HOLD")
 def test_20_two_valid_divergent_source_ancestries(self):
  old=self.source;self.grow()
  result=self.check(self.record(copies=[old,self.source]),"RETAINED_OPERATOR_DISPUTE_HOLD")
  self.assertEqual(result["retained_disputes"],1)
 def test_21_dispute_persists_restart(self):
  old=self.source;self.grow()
  self.record(copies=[old,self.source])
  self.check(self.open().inspect(),"RETAINED_OPERATOR_DISPUTE_HOLD")
 def test_22_dispute_persists_after_parity(self):
  old=self.source;self.grow()
  self.record(copies=[old,self.source]);self.record(epoch=2)
  self.check(self.open().inspect(),"RETAINED_OPERATOR_DISPUTE_HOLD")
 def test_23_historical_prefix_growth(self):
  self.record();self.grow()
  self.check(self.record(epoch=2),"SYNTHETIC_OPERATOR_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_24_old_source_population_rollback(self):
  old=self.source;self.grow();self.record()
  self.check(self.record(claims=self.pair(2,[old,old]),copies=[old,old]),
   "HISTORICAL_OPERATOR_SOURCE_ROLLBACK_HOLD")
 def test_25_signed_source_prefix_replacement(self):
  self.record()
  self.f.path.write_bytes(b"")
  self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.record(epoch=2),"HISTORICAL_OPERATOR_SOURCE_PREFIX_FORK_HOLD")
 def test_26_missing_second_copy(self):
  self.check(self.reg.record(self.pair(),[self.source],expected_tip=ZERO),
   "TWO_EXACT_OPERATOR_SOURCE_COPIES_REQUIRED_HOLD")
 def test_27_corrupted_source(self):
  self.check(self.record(claims=self.pair(),copies=[self.source,b"bad\n"]),
   "INVALID_SIGNED_ENVELOPE_ANCESTRY_HOLD")
 def test_28_truncated_source(self):
  self.check(self.record(claims=self.pair(),copies=[self.source,self.source[:-1]]),
   "INVALID_SIGNED_ENVELOPE_ANCESTRY_HOLD")
 def test_29_missing_expected_tip(self):
  self.check(self.reg.record(self.pair(),[self.source]*2,expected_tip=None),
   "EXPECTED_OPERATOR_INVENTORY_TIP_REQUIRED_HOLD")
 def test_30_stale_expected_tip(self):
  self.record()
  self.check(self.reg.record(self.pair(2),[self.source]*2,expected_tip=ZERO),
   "EXPECTED_OPERATOR_INVENTORY_TIP_FORK_HOLD")
 def test_31_truncated_inventory(self):
  self.record();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_OPERATOR_INVENTORY_HOLD")
 def test_32_corrupt_inventory(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_OPERATOR_INVENTORY_HOLD")
 def test_33_changed_event_digest(self):
  self.record();r=json.loads(self.path.read_text());r["digest"]=h("altered")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"OPERATOR_INVENTORY_DIGEST_FORK_HOLD")
 def test_34_no_auto_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.reg.record(self.pair(),[self.source]*2,expected_tip=ZERO),
    "CORRUPTED_OPERATOR_INVENTORY_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_35_missing_directory(self):
  other=Inventory(self.path.parent/"missing"/"ledger",self.ops,self.f.f.f.keep,
    original_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_36_cloned_operator_enrollment(self):
  op=dataclasses.replace(self.ops[1],public_key=self.ops[0].public_key,enrollment_sha256="")
  op=dataclasses.replace(op,enrollment_sha256=op.enrollment())
  with self.assertRaises(ValueError):
   Inventory(self.path,[self.ops[0],op],self.f.f.f.keep,
    original_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_37_deterministic_restart(self):
  self.record();self.assertEqual(self.open().inspect(),self.reg.inspect())
if __name__=="__main__":unittest.main()
