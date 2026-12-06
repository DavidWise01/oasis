//! AETHER-578: signed historical custodian enrollment qualification.
//! All policy fields are caller-supplied: no remote custody, preexistence,
//! physical control, or source independence is established by this module.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::external_succession_573::{self, Policy as HistoricalPolicy, SignedWitness};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::path::Path;

pub const SCHEMA: &str = "AETHER-578/signed-external-enrollment-v1";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Enrollment {
    pub schema: String,
    pub enrollment_id: String,
    pub custodian_id: String,
    pub custodian_control_root: String,
    pub custodian_administrator_id: String,
    pub custodian_key_sha256: String,
    pub historical_witness_sha256: String,
    pub prior_era_checkpoint_sha256: String,
    pub challenge_nonce: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedEnrollment {
    pub enrollment: Enrollment,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct EnrollmentPolicy {
    pub enrollment_id: String,
    pub enrollment_authority_key: PublicJwk,
    pub pinned_enrollment_authority_key_sha256: String,
    pub pinned_enrollment_sha256: String,
    pub pinned_prior_era_checkpoint_sha256: String,
    pub expected_challenge_nonce: String,
    pub origin_control_root: String,
    pub origin_administrator_id: String,
    pub origin_signer_key_sha256: String,
    pub used_enrollment_nonces: Vec<String>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub independently_authenticated_custody: bool,
    pub external_historical_retention_proven: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_hash(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn enrollment_hash(e: &Enrollment) -> Result<String, serde_json::Error> {
    serde_json::to_vec(e).map(|bytes| sha256_hex(&bytes))
}
pub fn assess(
    ledger: &Path,
    witness: &SignedWitness,
    historical_policy: &HistoricalPolicy,
    signed: &SignedEnrollment,
    policy: &EnrollmentPolicy,
) -> Verdict {
    let mut reasons: Vec<String> = Vec::new();
    let e = &signed.enrollment;
    if e.schema != SCHEMA || e.enrollment_id.is_empty() ||
       e.enrollment_id != policy.enrollment_id {
        reasons.push("ENROLLMENT_SCHEMA_OR_IDENTITY_MISMATCH".into());
    }
    if e.custodian_id.is_empty() || e.custodian_id != witness.witness.custodian_id ||
        e.custodian_id != historical_policy.expected_custodian_id {
        reasons.push("ENROLLMENT_CUSTODIAN_IDENTITY_MISMATCH".into());
    }
    if e.custodian_control_root.is_empty() || policy.origin_control_root.is_empty() ||
       e.custodian_control_root == policy.origin_control_root ||
       e.custodian_administrator_id.is_empty() ||
       policy.origin_administrator_id.is_empty() ||
       e.custodian_administrator_id == policy.origin_administrator_id {
        reasons.push("DECLARED_ENROLLMENT_CONTROL_COLLISION".into());
    }
    let witness_key_sha = serde_json::to_vec(&historical_policy.custodian_key)
        .ok().map(|bytes| sha256_hex(&bytes));
    if !valid_hash(&e.custodian_key_sha256) ||
        witness_key_sha.as_deref() != Some(e.custodian_key_sha256.as_str()) ||
        e.custodian_key_sha256 != historical_policy.pinned_custodian_key_sha256 ||
        e.custodian_key_sha256 == policy.origin_signer_key_sha256 {
        reasons.push("ENROLLED_CUSTODIAN_KEY_MISMATCH".into());
    }
    let historical_digest = external_succession_573::witness_hash(&witness.witness).ok();
    if !valid_hash(&e.historical_witness_sha256) ||
        historical_digest.as_deref() != Some(e.historical_witness_sha256.as_str()) {
        reasons.push("ENROLLMENT_WITNESS_COMMITMENT_MISMATCH".into());
    }
    if !valid_hash(&policy.pinned_prior_era_checkpoint_sha256) ||
        e.prior_era_checkpoint_sha256 != policy.pinned_prior_era_checkpoint_sha256 ||
        e.prior_era_checkpoint_sha256 == e.historical_witness_sha256 {
        reasons.push("PRIOR_ERA_CHECKPOINT_MISMATCH".into());
    }
    if e.challenge_nonce.is_empty() ||
        e.challenge_nonce != policy.expected_challenge_nonce ||
        policy.used_enrollment_nonces.contains(&e.challenge_nonce) ||
        e.challenge_nonce == witness.witness.challenge_nonce {
        reasons.push("ENROLLMENT_CHALLENGE_REPLAY_OR_MISMATCH".into());
    }
    let enrollment_digest = enrollment_hash(e).ok();
    if !valid_hash(&policy.pinned_enrollment_sha256) ||
        enrollment_digest.as_deref() != Some(policy.pinned_enrollment_sha256.as_str()) {
        reasons.push("ENROLLMENT_PIN_MISMATCH".into());
    }
    let authority_key_digest = serde_json::to_vec(&policy.enrollment_authority_key)
        .ok().map(|bytes| sha256_hex(&bytes));
    if !valid_hash(&policy.pinned_enrollment_authority_key_sha256) ||
        authority_key_digest.as_deref() !=
            Some(policy.pinned_enrollment_authority_key_sha256.as_str()) ||
        authority_key_digest == witness_key_sha {
        reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_SEPARATION_FAILED".into());
    }
    let signature = hex::decode(&signed.signature_hex).ok()
        .and_then(|bytes| Signature::from_slice(&bytes).ok());
    let signature_ok = match (
        verifying_key(&policy.enrollment_authority_key),
        serde_json::to_vec(e),
        signature,
    ) {
        (Ok(key), Ok(payload), Some(sig)) => key.verify(&payload, &sig).is_ok(),
        _ => false,
    };
    if !signature_ok {
        reasons.push("ENROLLMENT_SIGNATURE_INVALID".into());
    }
    let historical = external_succession_573::assess(ledger, witness, historical_policy);
    for reason in historical.reasons {
        reasons.push(format!("HISTORICAL_PREFIX:{reason}"));
    }
    Verdict {
        documentary_consistent: reasons.is_empty(),
        reasons,
        independently_authenticated_custody: false,
        external_historical_retention_proven: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false,
        may_recover: false,
    }
}
