//! AETHER-589: frozen witness enrollment and byte-exact external highwater
//! reconciliation. All trust anchors are provided by the caller, so this is
//! documentary qualification, NOT evidence of separately administered custody.
use crate::{acquisition_highwater_588::{self, Policy as HighwaterPolicy, SignedHighwater},
    sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-589/frozen-witness-enrollment-v1";
pub const MAX_SOURCE_BYTES: usize = 1_048_576;
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Enrollment {
    pub schema: String,
    pub witness_id: String,
    pub witness_control_root: String,
    pub witness_key_sha256: String,
    pub frozen_highwater_sha256: String,
    pub previous_enrollment_sha256: String,
    pub enrollment_nonce: String,
    pub enrollment_epoch: u64,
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
    pub pinned_previous_enrollment_sha256: String,
    pub expected_enrollment_nonce: String,
    pub consumed_enrollment_nonces: Vec<String>,
    pub expected_enrollment_epoch: u64,
    pub expected_acquired_bytes_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub verified_highwater_sha256: Option<String>,
    pub independent_historical_custody: bool,
    pub external_historical_retention_proven: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn enrollment_hash(e: &Enrollment) -> Result<String, serde_json::Error> {
    serde_json::to_vec(e).map(|b| sha256_hex(&b))
}
pub fn assess(
    ledger: &Path,
    acquired_highwater_file: &Path,
    enrollment_file: &Path,
    highwater_policy: &HighwaterPolicy,
    enrollment_policy: &Policy,
) -> Verdict {
    let mut reasons = Vec::<String>::new();
    let acquired_raw = fs::read(acquired_highwater_file).ok().filter(|v| {
        !v.is_empty() && v.len() <= MAX_SOURCE_BYTES
    });
    let signed_highwater: Option<SignedHighwater> = acquired_raw.as_deref()
        .and_then(|v| serde_json::from_slice(v).ok());
    if acquired_raw.is_none() || signed_highwater.is_none() {
        reasons.push("ACQUIRED_HIGHWATER_MISSING_OR_INVALID".into());
    }
    let acquired_hash = acquired_raw.as_ref().map(|b| sha256_hex(b));
    if !valid_sha(&enrollment_policy.expected_acquired_bytes_sha256) ||
        acquired_hash.as_deref() != Some(enrollment_policy.expected_acquired_bytes_sha256.as_str()) {
        reasons.push("ACQUIRED_HIGHWATER_BYTES_PIN_MISMATCH".into());
    }
    let enrollment_raw = fs::read(enrollment_file).ok().filter(|b| {
        !b.is_empty() && b.len() <= MAX_SOURCE_BYTES
    });
    let signed: Option<SignedEnrollment> = enrollment_raw.as_deref()
        .and_then(|v| serde_json::from_slice(v).ok());
    if signed.is_none() { reasons.push("FROZEN_ENROLLMENT_MISSING_OR_INVALID".into()); }
    if let Some(e) = signed.as_ref().map(|s| &s.record) {
        if e.schema != SCHEMA || e.witness_id.is_empty() ||
            e.witness_id != highwater_policy.expected_witness_id ||
            e.witness_control_root.is_empty() ||
            e.witness_control_root != highwater_policy.expected_witness_control_root {
            reasons.push("ENROLLMENT_WITNESS_IDENTITY_MISMATCH".into());
        }
        let witness_key_hash = serde_json::to_vec(&highwater_policy.pinned_witness_key)
            .ok().map(|b| sha256_hex(&b));
        if !valid_sha(&e.witness_key_sha256) ||
            witness_key_hash.as_deref() != Some(e.witness_key_sha256.as_str()) ||
            e.witness_key_sha256 != highwater_policy.pinned_witness_key_sha256 {
            reasons.push("ENROLLED_WITNESS_KEY_MISMATCH".into());
        }
        if !valid_sha(&e.frozen_highwater_sha256) ||
            acquired_hash.as_deref() != Some(e.frozen_highwater_sha256.as_str()) {
            reasons.push("ENROLLMENT_HIGHWATER_BYTE_BINDING_MISMATCH".into());
        }
        if !valid_sha(&enrollment_policy.pinned_previous_enrollment_sha256) ||
            e.previous_enrollment_sha256 != enrollment_policy.pinned_previous_enrollment_sha256 {
            reasons.push("ENROLLMENT_PREDECESSOR_MISMATCH".into());
        }
        if e.enrollment_nonce.is_empty() ||
            e.enrollment_nonce != enrollment_policy.expected_enrollment_nonce ||
            enrollment_policy.consumed_enrollment_nonces.contains(&e.enrollment_nonce) ||
            e.enrollment_epoch == 0 ||
            e.enrollment_epoch != enrollment_policy.expected_enrollment_epoch {
            reasons.push("ENROLLMENT_NONCE_REPLAY_OR_EPOCH_MISMATCH".into());
        }
        if !valid_sha(&enrollment_policy.pinned_enrollment_sha256) ||
            enrollment_hash(e).ok().as_deref() !=
                Some(enrollment_policy.pinned_enrollment_sha256.as_str()) {
            reasons.push("FROZEN_ENROLLMENT_PIN_MISMATCH".into());
        }
        let authority_hash = serde_json::to_vec(&enrollment_policy.authority_key)
            .ok().map(|b| sha256_hex(&b));
        if !valid_sha(&enrollment_policy.pinned_authority_key_sha256) ||
            authority_hash.as_deref() !=
                Some(enrollment_policy.pinned_authority_key_sha256.as_str()) ||
            authority_hash == witness_key_hash {
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_SEPARATION_FAILED".into());
        }
        let signature = signed.as_ref().and_then(|s| hex::decode(&s.signature_hex).ok())
            .and_then(|b| Signature::from_slice(&b).ok());
        let signature_ok = match (verifying_key(&enrollment_policy.authority_key),
            serde_json::to_vec(e), signature) {
            (Ok(key), Ok(raw), Some(sig)) => key.verify(&raw, &sig).is_ok(),
            _ => false,
        };
        if !signature_ok { reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()); }
    }
    if let Some(h) = signed_highwater.as_ref() {
        let result = acquisition_highwater_588::assess(ledger, h, highwater_policy);
        for reason in result.reasons {
            reasons.push(format!("HIGHWATER_588:{reason}"));
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons,
        verified_highwater_sha256: if signed_highwater.is_some() {acquired_hash} else {None},
        independent_historical_custody: false,
        external_historical_retention_proven: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
