import json,tempfile,unittest
from pathlib import Path
import triage_acquisition as t

class Triage410(unittest.TestCase):
 def setUp(self):
  self.base={"operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False,"trace":{},
   "evidence_origin":"GITHUB_API"}
  self.observed={**self.base,"classification":"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
   "reason":"REGISTERED_RUN_UNOBSERVED_HOLD",
   "trace":{"registration":{"classification":"REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD"}}}
 def test_no_run_is_discovery_not_crypto(self):
  v=t.triage(self.observed)
  self.assertEqual(v["classification"],"NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD")
  self.assertEqual(v["remediation_domain"],"DISCOVERY")
  self.assertFalse(v["trusted_timestamp_verified"])
 def test_disabled_workflow_is_registration(self):
  self.observed["reason"]="WORKFLOW_INACTIVE_HOLD"
  self.assertEqual(t.triage(self.observed)["remediation_domain"],"REGISTRATION")
 def test_api_quarantine_is_access(self):
  self.observed["reason"]="REGISTRATION_QUARANTINE_HOLD"
  self.assertEqual(t.triage(self.observed)["remediation_domain"],"ACCESS")
 def test_unknown_reason_no_crypto_patch(self):
  self.observed["reason"]="OTHER_REASON"
  r=t.triage(self.observed)
  self.assertEqual(r["remediation_domain"],"DISCOVERY")
 def test_unavailable_log_has_log_domain(self):
  self.observed.update(classification="AETHER409_LOG_NOT_QUALIFIED_HOLD",
                       reason="RUN_LOG_QUARANTINE_HOLD")
  self.assertEqual(t.triage(self.observed)["remediation_domain"],"LOG_ACQUISITION")
 def test_unqualified_three_way_has_correlation_domain(self):
  self.observed["classification"]="AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD"
  self.assertEqual(t.triage(self.observed)["remediation_domain"],"CORRELATION")
 def test_all_observed_success_no_patch(self):
  self.observed.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
   trace={"correlation":{"classification":"THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD"}},
   first_nonpassing_check=None)
  self.assertEqual(t.triage(self.observed)["classification"],"HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD")
 def test_observed_specific_failure_needs_replay(self):
  self.observed.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
    trace={"correlation":{"classification":"THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD"}},
    first_nonpassing_check="rekor_signed_checkpoint")
  r=t.triage(self.observed)
  self.assertEqual(r["remediation_domain"],"REKOR_CHECKPOINT")
  self.assertEqual(r["classification"],"CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD")
 def test_six_crypto_failure_categories(self):
  for key,val in t.CRYPTO_CATEGORIES.items():
   with self.subTest(key=key):
    self.observed.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
     trace={"correlation":{"classification":"THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD"}},
     first_nonpassing_check=key)
    self.assertEqual(t.triage(self.observed)["remediation_domain"],val)
 def test_unverified_failure_step_is_quarantine(self):
  self.observed.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
   trace={"correlation":{"classification":"THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD"}},
   first_nonpassing_check="imaginary")
  self.assertEqual(t.assess(self.observed)["classification"],"TRIAGE_QUARANTINE_HOLD")
 def test_success_and_failure_fork(self):
  self.observed.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
   trace={"correlation":{"classification":"THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD"}},
   first_nonpassing_check="tuf_published_chain")
  self.assertEqual(t.assess(self.observed)["classification"],"TRIAGE_QUARANTINE_HOLD")
 def test_simulated_report_cannot_claim_live(self):
  self.observed["classification"]="SIMULATED_THREE_WAY_CORRELATION_HOLD"
  self.assertEqual(t.triage(self.observed)["classification"],
   "SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD")
 def test_forged_authority(self):
  self.observed["operational_authority"]="PASS"
  self.assertEqual(t.assess(self.observed)["classification"],"TRIAGE_QUARANTINE_HOLD")
 def test_wrong_classification(self):
  self.observed["classification"]="APPROVED"
  self.assertEqual(t.assess(self.observed)["classification"],"TRIAGE_QUARANTINE_HOLD")
 def test_invalid_trace(self):
  self.observed["trace"]="bad"
  self.assertEqual(t.assess(self.observed)["classification"],"TRIAGE_QUARANTINE_HOLD")
 def test_unknown_trace_key(self):
  self.observed["trace"]={"external_witness":{"status":"PASS"}}
  self.assertEqual(t.assess(self.observed)["classification"],"TRIAGE_QUARANTINE_HOLD")
 def test_receipt_determinism(self):
  a=t.canonical(t.triage(self.observed));b=t.canonical(t.triage(self.observed))
  self.assertEqual(t.hashbytes(a),t.hashbytes(b))
 def test_create_only_receipt(self):
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/"result.json"
   digest=t.write_once(t.triage(self.observed),path)
   self.assertEqual(digest,t.hashbytes(path.read_bytes()))
   with self.assertRaises(FileExistsError):t.write_once(t.triage(self.observed),path)
 def test_input_symlink_rejected(self):
  with tempfile.TemporaryDirectory() as temp:
   original=Path(temp)/"a.json";original.write_text(json.dumps(self.observed))
   link=Path(temp)/"b.json";link.symlink_to(original)
   with self.assertRaisesRegex(ValueError,"INPUT_SYMLINK"):t.read_receipt(link)
 def test_empty_source_does_not_infer_failure(self):
  r={"operational_authority":"HOLD","physical_act_allowed":False,
     "classification":"SOURCE_ACQUISITION_NOT_OBSERVED_HOLD"}
  self.assertNotIn("CRYPTO",r["classification"])
 def test_recovery_quarantine_triage_is_access(self):
  self.observed["classification"]="AETHER409_ACQUISITION_QUARANTINE_HOLD"
  self.assertEqual(t.triage(self.observed)["remediation_domain"],"EVIDENCE_ACCESS")
 def test_no_physical_authority_even_after_success(self):
  self.observed.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
   trace={"correlation":{"classification":"THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD"}},
   first_nonpassing_check=None)
  result=t.triage(self.observed)
  self.assertFalse(result["physical_act_allowed"])
  self.assertFalse(result["historical_finality_verified"])
if __name__=="__main__":unittest.main()
