//! AETHER-571: external-checkpoint candidate verification.
//! This is documentary byte/commit binding, never proof of independent custody.
use crate::{sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};

pub const SCHEMA: &str = "AETHER-571/external-checkpoint-v1";
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Checkpoint {
    pub schema: String,
    pub run_id: u64,
    pub source_commit: String,
    pub artifact_sha256: String,
    pub report_sha256: String,
    pub manifest_sha256: String,
    pub prior_checkpoint_sha256: String,
    pub challenge_nonce: String,
    pub custodian_id: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedCheckpoint {
    pub record: Checkpoint,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Expectation {
    pub run_id: u64,
    pub source_commit: String,
    pub artifact_sha256: String,
    pub report_sha256: String,
    pub manifest_sha256: String,
    pub prior_checkpoint_sha256: String,
    pub expected_custodian_id: String,
    pub pinned_custodian_key_sha256: String,
    pub custodian_key: PublicJwk,
    pub seen_challenge_nonces: Vec<String>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Assessment {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_hash(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn checkpoint_hash(c: &Checkpoint) -> Result<String, serde_json::Error> {
    serde_json::to_vec(c).map(|b| sha256_hex(&b))
}
/// Signed checkpoint record and exact observed byte commitments must match.
/// Signatures establish key possession, NOT external historical retention or independence.
pub fn assess(
    signed: &SignedCheckpoint,
    expected: &Expectation,
    archive_bytes: &[u8],
    report_bytes: &[u8],
    manifest_bytes: &[u8],
) -> Assessment {
    let mut reasons = Vec::new();
    let c = &signed.record;
    if c.schema != SCHEMA { reasons.push("CHECKPOINT_SCHEMA_MISMATCH".into()); }
    if c.run_id == 0 || c.run_id != expected.run_id { reasons.push("RUN_ID_MISMATCH".into()); }
    if c.source_commit.len() != 40 || !c.source_commit.bytes().all(|b| b.is_ascii_hexdigit())
        || c.source_commit != expected.source_commit {
        reasons.push("SOURCE_COMMIT_MISMATCH".into());
    }
    if !valid_hash(&expected.artifact_sha256) || c.artifact_sha256 != expected.artifact_sha256
        || sha256_hex(archive_bytes) != expected.artifact_sha256 {
        reasons.push("ARTIFACT_BYTES_MISMATCH".into());
    }
    if !valid_hash(&expected.report_sha256) || c.report_sha256 != expected.report_sha256
        || sha256_hex(report_bytes) != expected.report_sha256 {
        reasons.push("REPORT_BYTES_MISMATCH".into());
    }
    if !valid_hash(&expected.manifest_sha256) || c.manifest_sha256 != expected.manifest_sha256
        || sha256_hex(manifest_bytes) != expected.manifest_sha256 {
        reasons.push("MANIFEST_BYTES_MISMATCH".into());
    }
    if !valid_hash(&expected.prior_checkpoint_sha256)
        || c.prior_checkpoint_sha256 != expected.prior_checkpoint_sha256 {
        reasons.push("PRIOR_CHECKPOINT_MISMATCH".into());
    }
    if c.challenge_nonce.is_empty() || expected.seen_challenge_nonces.contains(&c.challenge_nonce) {
        reasons.push("CHALLENGE_REPLAY_OR_ABSENT".into());
    }
    if c.custodian_id.is_empty() || c.custodian_id != expected.expected_custodian_id {
        reasons.push("CUSTODIAN_ID_MISMATCH".into());
    }
    let pinned_key = serde_json::to_vec(&expected.custodian_key).ok().map(|b| sha256_hex(&b));
    if !valid_hash(&expected.pinned_custodian_key_sha256)
        || pinned_key.as_deref() != Some(expected.pinned_custodian_key_sha256.as_str()) {
        reasons.push("CUSTODIAN_KEY_PIN_MISMATCH".into());
    }
    let signed_bytes = serde_json::to_vec(c);
    let signature = hex::decode(&signed.signature_hex).ok()
        .and_then(|b| Signature::from_slice(&b).ok());
    let valid_signature = match (verifying_key(&expected.custodian_key), signed_bytes, signature) {
        (Ok(k), Ok(message), Some(s)) => k.verify(&message, &s).is_ok(),
        _ => false,
    };
    if !valid_signature { reasons.push("CHECKPOINT_SIGNATURE_INVALID".into()); }
    Assessment {
        documentary_consistent: reasons.is_empty(),
        reasons,
        independently_authenticated_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false,
        may_recover: false,
    }
}
