//! AETHER-601 — frozen signed AETHER-600 acquisition highwater and
//! witness-enrollment readback. Claims of separate sources are not accepted
//! as proof of independently administered or historically retained custody.
use crate::{
    acquisition_highwater_600::{self, Policy as HighwaterPolicy, SignedHighwater},
    sha256_hex, verifying_key, PublicJwk,
};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-601/frozen-acquisition-witness-enrollment-v1";
pub const MAX_BYTES: usize = 1_048_576;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Enrollment {
    pub schema: String,
    pub witness_id: String,
    pub witness_control_root: String,
    pub witness_key_sha256: String,
    pub highwater_bytes_sha256: String,
    pub predecessor_enrollment_sha256: String,
    pub nonce: String,
    pub epoch: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedEnrollment {
    pub record: Enrollment,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Policy {
    pub authority_key: PublicJwk,
    pub pinned_authority_key_sha256: String,
    pub pinned_enrollment_sha256: String,
    pub pinned_predecessor_enrollment_sha256: String,
    pub pinned_highwater_bytes_sha256: String,
    pub expected_nonce: String,
    pub consumed_nonces: Vec<String>,
    pub expected_epoch: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub observed_highwater_bytes_sha256: Option<String>,
    pub independent_historical_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn enrollment_hash(e: &Enrollment) -> Result<String, serde_json::Error> {
    serde_json::to_vec(e).map(|bytes| sha256_hex(&bytes))
}
fn read_file(path: &Path) -> Option<Vec<u8>> {
    fs::read(path).ok().filter(|v| !v.is_empty() && v.len() <= MAX_BYTES)
}
/// Read two materialized copies of each frozen object and bind the enrolled
/// witness to the exact signed highwater bytes and AETHER-599 receipt ancestry.
/// Source origin, chronology, and independent custodianship remain unverified.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal_599: &Path,
    highwater_a: &Path, highwater_b: &Path,
    enrollment_a: &Path, enrollment_b: &Path,
    highwater_policy: &HighwaterPolicy,
    enrollment_policy: &Policy,
) -> Verdict {
    let mut reasons = Vec::new();
    let ha = read_file(highwater_a);
    let hb = read_file(highwater_b);
    let ea = read_file(enrollment_a);
    let eb = read_file(enrollment_b);
    if ha.is_none() || hb.is_none() || ha != hb {
        reasons.push("HIGHWATER_READBACK_MISSING_OR_DIVERGENT".into());
    }
    if ea.is_none() || eb.is_none() || ea != eb {
        reasons.push("ENROLLMENT_READBACK_MISSING_OR_DIVERGENT".into());
    }
    let digest = ha.as_deref().map(sha256_hex);
    if !valid_sha(&enrollment_policy.pinned_highwater_bytes_sha256) ||
        digest.as_deref() != Some(enrollment_policy.pinned_highwater_bytes_sha256.as_str()) {
        reasons.push("FROZEN_HIGHWATER_BYTES_PIN_MISMATCH".into());
    }
    let signed_highwater: Option<SignedHighwater> = ha.as_deref()
        .and_then(|bytes| serde_json::from_slice(bytes).ok());
    if let Some(checkpoint) = signed_highwater.as_ref() {
        let verdict = acquisition_highwater_600::assess(journal_599, checkpoint, highwater_policy);
        reasons.extend(verdict.reasons.into_iter().map(|r| format!("HIGHWATER_600:{r}")));
    } else {
        reasons.push("SIGNED_HIGHWATER_MISSING_OR_INVALID".into());
    }
    let enrollment: Option<SignedEnrollment> = ea.as_deref()
        .and_then(|bytes| serde_json::from_slice(bytes).ok());
    if let Some(signed) = enrollment.as_ref() {
        let e = &signed.record;
        if e.schema != SCHEMA || e.witness_id.is_empty() ||
            e.witness_id != highwater_policy.expected_witness_id ||
            e.witness_control_root.is_empty() ||
            e.witness_control_root != highwater_policy.expected_witness_control_root {
            reasons.push("WITNESS_ENROLLMENT_IDENTITY_MISMATCH".into());
        }
        let witness_key_sha = serde_json::to_vec(&highwater_policy.pinned_witness_key)
            .ok().map(|bytes| sha256_hex(&bytes));
        if !valid_sha(&e.witness_key_sha256) ||
            witness_key_sha.as_deref() != Some(e.witness_key_sha256.as_str()) ||
            e.witness_key_sha256 != highwater_policy.pinned_witness_key_sha256 {
            reasons.push("ENROLLED_WITNESS_KEY_MISMATCH".into());
        }
        if !valid_sha(&e.highwater_bytes_sha256) ||
            digest.as_deref() != Some(e.highwater_bytes_sha256.as_str()) {
            reasons.push("ENROLLMENT_HIGHWATER_BINDING_MISMATCH".into());
        }
        if !valid_sha(&enrollment_policy.pinned_predecessor_enrollment_sha256) ||
            e.predecessor_enrollment_sha256 !=
                enrollment_policy.pinned_predecessor_enrollment_sha256 {
            reasons.push("ENROLLMENT_PREDECESSOR_MISMATCH".into());
        }
        if e.epoch == 0 || e.epoch != enrollment_policy.expected_epoch ||
            e.nonce.is_empty() || e.nonce != enrollment_policy.expected_nonce ||
            e.nonce == highwater_policy.expected_witness_nonce ||
            enrollment_policy.consumed_nonces.contains(&e.nonce) {
            reasons.push("ENROLLMENT_NONCE_REPLAY_OR_EPOCH_MISMATCH".into());
        }
        if !valid_sha(&enrollment_policy.pinned_enrollment_sha256) ||
            enrollment_hash(e).ok().as_deref() !=
                Some(enrollment_policy.pinned_enrollment_sha256.as_str()) {
            reasons.push("ENROLLMENT_RECORD_PIN_MISMATCH".into());
        }
        let authority_sha = serde_json::to_vec(&enrollment_policy.authority_key)
            .ok().map(|bytes| sha256_hex(&bytes));
        if !valid_sha(&enrollment_policy.pinned_authority_key_sha256) ||
            authority_sha.as_deref() != Some(enrollment_policy.pinned_authority_key_sha256.as_str()) ||
            authority_sha == witness_key_sha {
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION".into());
        }
        let sig = hex::decode(&signed.signature_hex).ok()
            .and_then(|bytes| Signature::from_slice(&bytes).ok());
        match (verifying_key(&enrollment_policy.authority_key), serde_json::to_vec(e), sig) {
            (Ok(key), Ok(bytes), Some(sig)) if key.verify(&bytes, &sig).is_ok() => {},
            _ => reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()),
        }
    } else {
        reasons.push("SIGNED_ENROLLMENT_MISSING_OR_INVALID".into());
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons,
        observed_highwater_bytes_sha256: digest,
        independent_historical_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
