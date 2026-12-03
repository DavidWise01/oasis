import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"507"))
import test_challenge as fixture507
from tls_boundary import Admission,Endpoint,Observation,Quarantine,fixture,real_tls_get,canonical,digest,ZERO

def sha(v):return hashlib.sha256(v).hexdigest()
def h(v):return sha(v.encode())
class TLSBoundaryTests(unittest.TestCase):
 def setUp(self):
  f=fixture507.WitnessTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append()
  self.source=f.path.read_bytes()
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=Path(self.temp.name)/"observations.jsonl"
  self.pins=[Endpoint(f.witnesses[i].identity,"keeper-"+str(i)+".example","/archive/507.jsonl",sha(self.source)) for i in range(2)]
  self.admission=self.open()
 def open(self):return Admission(self.path,self.f.witnesses,artifact_id=15633242795,
   original_sha256=self.f.fixture.original,frozen_sha256=self.f.fixture.frozen)
 def observations(self,pins=None,source=None):
  if source is None:source=self.source
  if pins is None:pins=self.pins
  return [fixture(p,source) for p in pins]
 def submit(self,observations=None,endpoints=None,source=None,epoch=1):
  if endpoints is None:endpoints=self.pins
  if source is None:source=self.source
  if observations is None:observations=self.observations(endpoints)
  return self.admission.submit(observations,endpoints,source,
   nonce="challenge-"+str(epoch)+"-abcdefghijklmnopqrstuvwxyz",
   expected_head=self.admission.inspect()["ledger_tip"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code);self.assertEqual(r["authority"],"HOLD")
  self.assertFalse(r["verified_independent_external_retention"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["independent_administrators"],0)
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"]);self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.admission.inspect(),"LOCAL_ACQUISITION_REPLAY_HOLD")
 def test_02_two_synthetic_source_copies(self):
  r=self.check(self.submit(),"SIMULATED_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["real_tls_observations_in_this_attempt"],0)
 def test_03_restart_head_parity(self):
  r=self.submit()
  self.check(self.open().inspect(expected_head=r["ledger_tip"]),"LOCAL_ACQUISITION_REPLAY_HOLD")
 def test_04_second_challenge(self):
  self.submit()
  self.assertEqual(self.check(self.submit(epoch=2),"SIMULATED_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD")["records"],2)
 def test_05_replayed_challenge(self):
  self.submit()
  self.check(self.submit(),"CONSUMED_ACQUISITION_CHALLENGE_HOLD")
 def test_06_replay_after_restart(self):
  self.submit();d=self.open()
  self.check(d.submit(self.observations(),self.pins,self.source,
    nonce="challenge-1-abcdefghijklmnopqrstuvwxyz",expected_head=d.inspect()["ledger_tip"]),
    "CONSUMED_ACQUISITION_CHALLENGE_HOLD")
 def test_07_cloned_host(self):
  pins=[self.pins[0],dataclasses.replace(self.pins[1],hostname=self.pins[0].hostname)]
  self.check(self.submit(endpoints=pins),"ENDPOINT_MIRROR_OR_IDENTITY_ALIAS_HOLD")
 def test_08_cloned_witness_identity(self):
  pins=[self.pins[0],dataclasses.replace(self.pins[1],witness_id=self.pins[0].witness_id)]
  self.check(self.submit(endpoints=pins),"ENDPOINT_MIRROR_OR_IDENTITY_ALIAS_HOLD")
 def test_09_changed_host_observation(self):
  obs=self.observations();obs[0]=dataclasses.replace(obs[0],hostname="substitute.example")
  self.check(self.submit(observations=obs),"OBSERVATION_ENDPOINT_SUBSTITUTION_HOLD")
 def test_10_wrong_expected_pin_digest(self):
  pins=[dataclasses.replace(self.pins[0],expected_sha256=h("wrong")),self.pins[1]]
  self.check(self.submit(endpoints=pins),"PINNED_EXTERNAL_DIGEST_FORK_HOLD")
 def test_11_proxy_refused(self):
  obs=self.observations();obs[0]=dataclasses.replace(obs[0],proxy=True)
  self.check(self.submit(observations=obs),"UNTRUSTED_HTTP_REDIRECT_OR_PROXY_HOLD")
 def test_12_redirect_refused(self):
  obs=self.observations();obs[0]=dataclasses.replace(obs[0],redirect=True)
  self.check(self.submit(observations=obs),"UNTRUSTED_HTTP_REDIRECT_OR_PROXY_HOLD")
 def test_13_http_failure(self):
  obs=self.observations();obs[0]=dataclasses.replace(obs[0],status=404)
  self.check(self.submit(observations=obs),"UNTRUSTED_HTTP_REDIRECT_OR_PROXY_HOLD")
 def test_14_truncated_source_history(self):
  self.check(self.submit(source=self.source[:-1]),"INVALID_WITNESS_LEDGER_HISTORY_HOLD")
 def test_15_corrupt_source_history(self):
  self.check(self.submit(source=b"corrupt\n"),"INVALID_WITNESS_LEDGER_HISTORY_HOLD")
 def test_16_forged_transport_not_possible_from_fixture_helper(self):
  ob=fixture(self.pins[0],self.source,transport="OS_TLS_VERIFIED",tls_verified=True)
  self.assertEqual(ob.transport,"INJECTED_FIXTURE")
  self.assertFalse(ob.tls_verified)
 def test_17_simulated_copy_divergence_persistent(self):
  other=b"replacement-not-valid-archive"
  pins=[self.pins[0],dataclasses.replace(self.pins[1],expected_sha256=sha(other))]
  obs=[fixture(pins[0],self.source),fixture(pins[1],other)]
  r=self.check(self.submit(obs,pins),"PRESERVED_ACQUISITION_FORK_HOLD")
  self.assertEqual(r["conflicts"],1)
  self.check(self.open().inspect(),"PRESERVED_ACQUISITION_FORK_HOLD")
 def test_18_fork_retained_after_matching(self):
  other=b"replacement-not-valid-archive"
  pins=[self.pins[0],dataclasses.replace(self.pins[1],expected_sha256=sha(other))]
  self.submit([fixture(pins[0],self.source),fixture(pins[1],other)],pins)
  self.submit(epoch=2)
  self.check(self.open().inspect(),"PRESERVED_ACQUISITION_FORK_HOLD")
 def test_19_stale_expected_head(self):
  self.submit()
  self.check(self.admission.submit(self.observations(),self.pins,self.source,
    nonce="challenge-2-abcdefghijklmnopqrstuvwxyz",expected_head=ZERO),
    "EXPECTED_ACQUISITION_HEAD_FORK_HOLD")
 def test_20_truncated_journal(self):
  self.submit();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_ACQUISITION_JOURNAL_HOLD")
 def test_21_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_ACQUISITION_JOURNAL_HOLD")
 def test_22_digest_rewritten(self):
  self.submit();r=json.loads(self.path.read_text());r["digest"]=h("changed")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"ACQUISITION_DIGEST_FORK_HOLD")
 def test_23_no_historical_repair(self):
  self.path.write_bytes(b"corrupted\n");old=self.path.read_bytes()
  self.check(self.admission.submit(self.observations(),self.pins,self.source,
    nonce="challenge-3-abcdefghijklmnopqrstuvwxyz",expected_head=ZERO),
    "CORRUPTED_ACQUISITION_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_24_missing_storage_directory(self):
  other=Admission(self.path.parent/"missing"/"observation.jsonl",self.f.witnesses,
   artifact_id=15633242795,original_sha256=self.f.fixture.original,
   frozen_sha256=self.f.fixture.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_25_invalid_https_endpoint(self):
  e=dataclasses.replace(self.pins[0],hostname="127.0.0.1")
  # This is syntactically a DNS-like pin; the caller still never probes it here.
  self.assertTrue(e.valid())
  with self.assertRaises(Quarantine) as q:
   real_tls_get(dataclasses.replace(e,path="/a?b"))
  self.assertEqual(q.exception.code,"INVALID_PINNED_ENDPOINT_HOLD")
 def test_26_timeout_validation_no_network(self):
  with self.assertRaises(Quarantine) as q:real_tls_get(self.pins[0],timeout=0)
  self.assertEqual(q.exception.code,"INVALID_NETWORK_TIMEOUT_HOLD")
 def test_27_size_validation_no_network(self):
  with self.assertRaises(Quarantine) as q:real_tls_get(self.pins[0],max_bytes=0)
  self.assertEqual(q.exception.code,"INVALID_NETWORK_BUDGET_HOLD")
 def test_28_deterministic_restart(self):
  self.submit();self.assertEqual(self.open().inspect(),self.admission.inspect())
if __name__=="__main__":unittest.main()
