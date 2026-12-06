//! AETHER-598: exact two-file readback of AETHER-597 signed highwater
//! and a separate signer-enrolled custody claim. All source files and trust
//! pins are supplied by the caller. This does not prove independent network
//! acquisition, separate administration or historical custody.
use crate::{
    succession_highwater_597::{self, Policy as HighwaterPolicy, SignedHighwater},
    sha256_hex, verifying_key, PublicJwk,
};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-598/frozen-succession-readback-v1";
pub const MAX_BYTES: usize = 1_048_576;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CustodianEnrollment {
    pub schema: String,
    pub custodian_id: String,
    pub custodian_control_root: String,
    pub custodian_key_sha256: String,
    pub highwater_bytes_sha256: String,
    pub predecessor_enrollment_sha256: String,
    pub enrollment_nonce: String,
    pub enrollment_epoch: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedEnrollment {
    pub record: CustodianEnrollment,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Policy {
    pub authority_key: PublicJwk,
    pub pinned_authority_key_sha256: String,
    pub pinned_enrollment_sha256: String,
    pub pinned_predecessor_enrollment_sha256: String,
    pub expected_nonce: String,
    pub consumed_enrollment_nonces: Vec<String>,
    pub expected_epoch: u64,
    pub pinned_highwater_bytes_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub highwater_bytes_sha256: Option<String>,
    pub independently_authenticated_custody: bool,
    pub external_historical_retention_proven: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn sha_valid(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn enrollment_hash(e: &CustodianEnrollment) -> Result<String, serde_json::Error> {
    serde_json::to_vec(e).map(|raw| sha256_hex(&raw))
}
fn read_bounded(path: &Path) -> Option<Vec<u8>> {
    fs::read(path).ok().filter(|v| !v.is_empty() && v.len() <= MAX_BYTES)
}
/// Validates materialized file pairs against signed custody enrollment and
/// AETHER-597 receipt ancestry. No transport or independent storage claim is trusted.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal: &Path,
    highwater_a: &Path,
    highwater_b: &Path,
    enrollment_a: &Path,
    enrollment_b: &Path,
    highwater_policy: &HighwaterPolicy,
    enrollment_policy: &Policy,
) -> Verdict {
    let mut reasons = Vec::new();
    let ha = read_bounded(highwater_a);
    let hb = read_bounded(highwater_b);
    let ea = read_bounded(enrollment_a);
    let eb = read_bounded(enrollment_b);
    if ha.is_none() || hb.is_none() || ha != hb {
        reasons.push("FROZEN_HIGHWATER_BYTES_DIVERGENCE".into());
    }
    if ea.is_none() || eb.is_none() || ea != eb {
        reasons.push("FROZEN_ENROLLMENT_BYTES_DIVERGENCE".into());
    }
    let digest = ha.as_deref().map(sha256_hex);
    if !sha_valid(&enrollment_policy.pinned_highwater_bytes_sha256) ||
        digest.as_deref() != Some(enrollment_policy.pinned_highwater_bytes_sha256.as_str()) {
        reasons.push("FROZEN_HIGHWATER_BYTE_PIN_MISMATCH".into());
    }
    let signed_highwater: Option<SignedHighwater> = ha.as_deref()
        .and_then(|raw| serde_json::from_slice(raw).ok());
    if let Some(h) = signed_highwater.as_ref() {
        let verdict = succession_highwater_597::assess(journal, h, highwater_policy);
        for reason in verdict.reasons {
            reasons.push(format!("HIGHWATER_597:{reason}"));
        }
    } else {
        reasons.push("FROZEN_SIGNED_HIGHWATER_INVALID".into());
    }
    let enrollment: Option<SignedEnrollment> = ea.as_deref()
        .and_then(|raw| serde_json::from_slice(raw).ok());
    if let Some(signed) = enrollment.as_ref() {
        let record = &signed.record;
        if record.schema != SCHEMA || record.custodian_id.is_empty() ||
            record.custodian_id != highwater_policy.expected_custodian_id ||
            record.custodian_control_root.is_empty() ||
            record.custodian_control_root != highwater_policy.expected_control_root {
            reasons.push("ENROLLED_CUSTODIAN_IDENTITY_MISMATCH".into());
        }
        let key_sha = serde_json::to_vec(&highwater_policy.pinned_key)
            .ok().map(|v| sha256_hex(&v));
        if !sha_valid(&record.custodian_key_sha256) ||
            key_sha.as_deref() != Some(record.custodian_key_sha256.as_str()) ||
            record.custodian_key_sha256 != highwater_policy.pinned_key_sha256 {
            reasons.push("ENROLLED_CUSTODIAN_KEY_MISMATCH".into());
        }
        if !sha_valid(&record.highwater_bytes_sha256) ||
            digest.as_deref() != Some(record.highwater_bytes_sha256.as_str()) {
            reasons.push("ENROLLED_HIGHWATER_BYTE_BINDING_MISMATCH".into());
        }
        if !sha_valid(&enrollment_policy.pinned_predecessor_enrollment_sha256) ||
            record.predecessor_enrollment_sha256 !=
                enrollment_policy.pinned_predecessor_enrollment_sha256 {
            reasons.push("ENROLLMENT_PREDECESSOR_MISMATCH".into());
        }
        if record.enrollment_epoch == 0 ||
            record.enrollment_epoch != enrollment_policy.expected_epoch ||
            record.enrollment_nonce.is_empty() ||
            record.enrollment_nonce != enrollment_policy.expected_nonce ||
            record.enrollment_nonce == highwater_policy.expected_checkpoint_nonce ||
            enrollment_policy.consumed_enrollment_nonces.contains(&record.enrollment_nonce) {
            reasons.push("ENROLLMENT_NONCE_REPLAY_OR_EPOCH".into());
        }
        if !sha_valid(&enrollment_policy.pinned_enrollment_sha256) ||
            enrollment_hash(record).ok().as_deref() !=
                Some(enrollment_policy.pinned_enrollment_sha256.as_str()) {
            reasons.push("ENROLLMENT_DOCUMENT_PIN_MISMATCH".into());
        }
        let authority_sha = serde_json::to_vec(&enrollment_policy.authority_key)
            .ok().map(|v| sha256_hex(&v));
        if !sha_valid(&enrollment_policy.pinned_authority_key_sha256) ||
            authority_sha.as_deref() !=
                Some(enrollment_policy.pinned_authority_key_sha256.as_str()) ||
            authority_sha == key_sha {
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION".into());
        }
        let sig = hex::decode(&signed.signature_hex).ok()
            .and_then(|v| Signature::from_slice(&v).ok());
        match (verifying_key(&enrollment_policy.authority_key),
            serde_json::to_vec(record), sig) {
            (Ok(key), Ok(raw), Some(sig)) if key.verify(&raw, &sig).is_ok() => {},
            _ => reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()),
        }
    } else {
        reasons.push("FROZEN_SIGNED_ENROLLMENT_INVALID".into());
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons,
        highwater_bytes_sha256: digest, independently_authenticated_custody: false,
        external_historical_retention_proven: false, operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
