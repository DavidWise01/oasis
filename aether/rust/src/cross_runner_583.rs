//! AETHER-583: two-runner signed readback convergence over an AETHER-582 highwater.
//! "Distinct" runner identifiers and self-reported control roots are documentary
//! claims, NOT proof of separate administration or historical custody.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::acquired_highwater_582::{self, Verdict as AcquisitionVerdict};
use crate::highwater_checkpoint_580::Policy as HighwaterPolicy;
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::path::Path;

pub const SCHEMA: &str = "AETHER-583/signed-runner-readback-v1";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct RunnerReceipt {
    pub schema: String,
    pub runner_id: String,
    pub operator_id: String,
    pub administrator_id: String,
    pub control_root: String,
    pub source_commit: String,
    pub run_id: u64,
    pub challenge_nonce: String,
    pub highwater_bytes_sha256: String,
    pub acquisition_report_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedRunnerReceipt {
    pub record: RunnerReceipt,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct RunnerPolicy {
    pub expected_runner_id: String,
    pub expected_challenge_nonce: String,
    pub key: PublicJwk,
    pub pinned_key_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Expectation {
    pub run_id: u64,
    pub source_commit: String,
    pub expected_highwater_sha256: String,
    pub previously_used_challenges: Vec<String>,
}
pub struct Input<'a> {
    pub journal: &'a Path,
    pub acquired_bytes: &'a Path,
    pub acquisition_report: &'a Path,
    pub highwater_policy: &'a HighwaterPolicy,
    pub signed_runner: &'a SignedRunnerReceipt,
    pub runner_policy: &'a RunnerPolicy,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn sha_valid(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
fn runner_check(input: &Input<'_>, e: &Expectation, side: &str, errors: &mut Vec<String>) {
    let r = &input.signed_runner.record;
    let mut add = |reason: &str| errors.push(format!("{side}:{reason}"));
    if r.schema != SCHEMA || r.runner_id.is_empty()
        || r.runner_id != input.runner_policy.expected_runner_id
        || r.run_id == 0 || r.run_id != e.run_id
        || r.source_commit != e.source_commit {
        add("RUNNER_IDENTITY_OR_COMMIT_MISMATCH");
    }
    if r.challenge_nonce.is_empty()
        || r.challenge_nonce != input.runner_policy.expected_challenge_nonce
        || e.previously_used_challenges.contains(&r.challenge_nonce) {
        add("RUNNER_CHALLENGE_REPLAY_OR_MISMATCH");
    }
    if !sha_valid(&input.runner_policy.pinned_key_sha256)
        || serde_json::to_vec(&input.runner_policy.key).ok()
            .map(|bytes| sha256_hex(&bytes))
            .as_deref() != Some(input.runner_policy.pinned_key_sha256.as_str()) {
        add("RUNNER_KEY_PIN_INVALID");
    }
    let sig = hex::decode(&input.signed_runner.signature_hex).ok()
        .and_then(|bytes| Signature::from_slice(&bytes).ok());
    let signature_valid = match (verifying_key(&input.runner_policy.key),
        serde_json::to_vec(r), sig) {
        (Ok(k), Ok(payload), Some(sig)) => k.verify(&payload, &sig).is_ok(),
        _ => false,
    };
    if !signature_valid { add("RUNNER_SIGNATURE_INVALID"); }
    if r.operator_id.is_empty() || r.administrator_id.is_empty() || r.control_root.is_empty() {
        add("RUNNER_CONTROL_IDENTITY_ABSENT");
    }
    if !sha_valid(&r.acquisition_report_sha256)
        || std::fs::read(input.acquisition_report).ok()
            .map(|raw| sha256_hex(&raw)).as_deref()
                != Some(r.acquisition_report_sha256.as_str()) {
        add("RUNNER_ACQUISITION_REPORT_BYTES_MISMATCH");
    }
    if r.highwater_bytes_sha256 != e.expected_highwater_sha256 {
        add("RUNNER_HIGHWATER_PIN_MISMATCH");
    }
    let a: AcquisitionVerdict = acquired_highwater_582::assess(
        input.journal, input.acquired_bytes, input.acquisition_report,
        &e.expected_highwater_sha256, input.highwater_policy);
    for reason in a.reasons { add(&format!("ACQUIRED:{reason}")); }
    if !a.documentary_consistent || !a.signed_highwater_verified
        || a.independently_authenticated_custody || a.operational_authority != "HOLD" {
        add("ACQUIRED_QUALIFICATION_NOT_VALID");
    }
}
/// Verify two signed runner receipts against independently supplied byte
/// acquisitions. This function cannot attest administrative independence.
pub fn assess(a: &Input<'_>, b: &Input<'_>, expected: &Expectation) -> Verdict {
    let mut errors = Vec::new();
    if expected.run_id == 0
        || expected.source_commit.len() != 40
        || !expected.source_commit.bytes().all(|b| b.is_ascii_hexdigit())
        || !sha_valid(&expected.expected_highwater_sha256) {
        errors.push("INVALID_EXPECTED_RUN_OR_DIGEST".into());
    }
    runner_check(a, expected, "A", &mut errors);
    runner_check(b, expected, "B", &mut errors);
    let ra = &a.signed_runner.record;
    let rb = &b.signed_runner.record;
    if ra.runner_id == rb.runner_id || ra.challenge_nonce == rb.challenge_nonce
        || ra.operator_id == rb.operator_id
        || ra.administrator_id == rb.administrator_id
        || ra.control_root == rb.control_root
        || a.runner_policy.pinned_key_sha256 == b.runner_policy.pinned_key_sha256 {
        errors.push("DECLARED_RUNNER_CONTROL_OR_CHALLENGE_COLLISION".into());
    }
    Verdict {
        documentary_consistent: errors.is_empty(),
        reasons: errors, independently_authenticated_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
