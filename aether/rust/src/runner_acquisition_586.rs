//! AETHER-586: exact acquired highwater readback bound to AETHER-585.
//! A caller-supplied acquisition report, hostname and SHA-256 pin do not
//! demonstrate external administration, prior retention, or independent custody.
use crate::{runner_highwater_585::{self, Policy, SignedHighwater}, sha256_hex};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-586/runner-highwater-acquisition-v1";
pub const MAX_READBACK_BYTES: usize = 1_048_576;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Acquisition {
    pub schema: String,
    pub source_url: String,
    pub source_host: String,
    pub acquisition_run_id: u64,
    pub challenge_nonce: String,
    pub observed_sha256: String,
    pub observed_bytes: u64,
    pub claimed_https_authenticated: bool,
    pub independently_administered: bool,
    pub custody_verified: bool,
    pub operational_authority: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct PinnedAcquisition {
    pub expected_url: String,
    pub expected_host: String,
    pub expected_run_id: u64,
    pub expected_challenge_nonce: String,
    pub previously_consumed_challenges: Vec<String>,
    pub expected_readback_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub signed_highwater_verified: bool,
    pub reasons: Vec<String>,
    pub acquired_sha256: Option<String>,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hold(reason: impl Into<String>) -> Verdict {
    Verdict { documentary_consistent: false, signed_highwater_verified: false,
        reasons: vec![reason.into()], acquired_sha256: None,
        independently_authenticated_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false }
}
fn sha_valid(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
/// Reconcile an already-downloaded byte file and documentary acquisition report
/// against separately provided expected identities and AETHER-585 signature policy.
/// No network call or independently administered source verification occurs here.
pub fn assess(
    journal: &Path,
    acquired_highwater: &Path,
    acquisition_report: &Path,
    pin: &PinnedAcquisition,
    highwater_policy: &Policy,
) -> Verdict {
    let bytes = match fs::read(acquired_highwater) {
        Ok(v) => v, Err(_) => return hold("ACQUIRED_HIGHWATER_UNAVAILABLE"),
    };
    if bytes.is_empty() || bytes.len() > MAX_READBACK_BYTES {
        return hold("ACQUIRED_HIGHWATER_SIZE_INVALID");
    }
    let report: Acquisition = match fs::read(acquisition_report).ok()
        .and_then(|v| serde_json::from_slice(&v).ok()) {
        Some(v) => v, None => return hold("ACQUISITION_REPORT_UNAVAILABLE_OR_INVALID"),
    };
    if report.schema != SCHEMA || report.independently_administered ||
        report.custody_verified || report.operational_authority != "HOLD" {
        return hold("ACQUISITION_REPORT_AUTHORITY_ESCALATION");
    }
    if !report.claimed_https_authenticated {
        return hold("HTTPS_AUTHENTICATION_NOT_REPORTED");
    }
    if !pin.expected_url.starts_with("https://") ||
        pin.expected_host.is_empty() || pin.expected_url != report.source_url ||
        pin.expected_host != report.source_host ||
        pin.expected_host.contains("github") ||
        pin.expected_host.contains("localhost") ||
        pin.expected_host.contains("internal") {
        return hold("EXTERNAL_SOURCE_IDENTITY_OR_URL_MISMATCH");
    }
    if report.acquisition_run_id == 0 || report.acquisition_run_id != pin.expected_run_id ||
        report.acquisition_run_id != highwater_policy.expected_acquisition_run_id {
        return hold("ACQUISITION_RUN_ID_MISMATCH");
    }
    if report.challenge_nonce.is_empty() ||
        report.challenge_nonce != pin.expected_challenge_nonce ||
        pin.previously_consumed_challenges.contains(&report.challenge_nonce) ||
        report.challenge_nonce == highwater_policy.expected_challenge_nonce {
        return hold("ACQUISITION_CHALLENGE_REPLAY_OR_MISMATCH");
    }
    let actual_sha = sha256_hex(&bytes);
    if !sha_valid(&pin.expected_readback_sha256) ||
        pin.expected_readback_sha256 != actual_sha ||
        report.observed_sha256 != actual_sha ||
        report.observed_bytes != bytes.len() as u64 {
        return hold("ACQUIRED_HIGHWATER_BYTE_PIN_MISMATCH");
    }
    let signed: SignedHighwater = match serde_json::from_slice(&bytes) {
        Ok(v) => v, Err(_) => return hold("ACQUIRED_HIGHWATER_INVALID_JSON"),
    };
    let verified = runner_highwater_585::assess(journal, &signed, highwater_policy);
    if !verified.documentary_consistent {
        return Verdict { documentary_consistent: false, signed_highwater_verified: false,
            reasons: verified.reasons, acquired_sha256: Some(actual_sha),
            independently_authenticated_custody: false,
            operational_authority: "HOLD".into(),
            physical_act_allowed: false, may_recover: false };
    }
    Verdict { documentary_consistent: true, signed_highwater_verified: true,
        reasons: vec![], acquired_sha256: Some(actual_sha),
        independently_authenticated_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false }
}
