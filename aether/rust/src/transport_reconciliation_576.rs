//! AETHER-576: signed readback transcript reconciliation.
//! Transcript verification is NOT a TLS client, independent custody attestation,
//! or proof that caller-supplied metadata came from a separate administrator.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::independent_readback_575::Assessment as PriorAssessment;
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

pub const SCHEMA: &str = "AETHER-576/signed-transport-transcript-v1";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Transcript {
    pub schema: String,
    pub endpoint: String,
    pub run_id: u64,
    pub source_commit: String,
    pub challenge_nonce: String,
    pub response_sha256: String,
    pub witness_sha256: String,
    pub source_id: String,
    pub control_root: String,
    pub operator_id: String,
    pub administrator_id: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SignedTranscript {
    pub transcript: Transcript,
    pub signature_hex: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SourcePin {
    pub endpoint: String,
    pub source_id: String,
    pub key: PublicJwk,
    pub key_sha256: String,
    pub challenge_nonce: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Expected {
    pub run_id: u64,
    pub source_commit: String,
    pub historical_witness_sha256: String,
    pub response_sha256: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Assessment {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub transport_authenticated_externally: bool,
    pub historical_custody_independent: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hash64(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
fn commit40(s: &str) -> bool {
    s.len() == 40 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
fn valid_https_endpoint(s: &str) -> bool {
    let Some(without_scheme) = s.strip_prefix("https://") else { return false; };
    let authority = without_scheme.split('/').next().unwrap_or("");
    !authority.is_empty() && authority.contains('.') &&
        !authority.chars().any(|c| matches!(c, '@' | ':' | '#' | '?' | ' ' | '\\' | '\t' | '\n')) &&
        !without_scheme.chars().any(|c| matches!(c, '#' | '\\' | '\n' | '\r')) &&
        !s.chars().any(char::is_control)
}
fn signature_valid(signed: &SignedTranscript, pin: &SourcePin) -> bool {
    let key_hash = serde_json::to_vec(&pin.key).ok().map(|bytes| sha256_hex(&bytes));
    if !hash64(&pin.key_sha256) || key_hash.as_deref() != Some(pin.key_sha256.as_str()) {
        return false;
    }
    let sig = hex::decode(&signed.signature_hex).ok()
        .and_then(|raw| Signature::from_slice(&raw).ok());
    match (verifying_key(&pin.key), serde_json::to_vec(&signed.transcript), sig) {
        (Ok(key), Ok(bytes), Some(signature)) => key.verify(&bytes, &signature).is_ok(),
        _ => false,
    }
}
/// Compare two supplied transport transcripts against actual response bytes,
/// pinned identities, and a successful AETHER-575 documentary assessment.
/// No HTTP request is performed: a signed transcript cannot itself certify
/// TLS transport, remote persistence, or administrative independence.
pub fn assess(
    prior: &PriorAssessment,
    a: &SignedTranscript,
    b: &SignedTranscript,
    pin_a: &SourcePin,
    pin_b: &SourcePin,
    response_a: &[u8],
    response_b: &[u8],
    expected: &Expected,
) -> Assessment {
    let mut reasons = BTreeSet::<String>::new();
    if !prior.documentary_consistent || !prior.reasons.is_empty() {
        reasons.insert("PRIOR_DOCUMENTARY_GATE_NOT_PASSED".into());
    }
    if expected.run_id == 0 || !commit40(&expected.source_commit)
        || !hash64(&expected.historical_witness_sha256)
        || !hash64(&expected.response_sha256) {
        reasons.insert("EXPECTED_IDENTITY_OR_DIGEST_INVALID".into());
    }
    let actual_a = sha256_hex(response_a);
    let actual_b = sha256_hex(response_b);
    if actual_a != actual_b { reasons.insert("TRANSPORT_RESPONSE_DIVERGENCE".into()); }
    if actual_a != expected.response_sha256 || actual_b != expected.response_sha256 {
        reasons.insert("TRANSPORT_RESPONSE_PIN_MISMATCH".into());
    }
    for (signed, pin, actual) in [(a,pin_a,&actual_a),(b,pin_b,&actual_b)] {
        let t = &signed.transcript;
        if t.schema != SCHEMA || t.run_id != expected.run_id
            || t.source_commit != expected.source_commit {
            reasons.insert("TRANSCRIPT_RUN_OR_COMMIT_MISMATCH".into());
        }
        if !valid_https_endpoint(&t.endpoint) || t.endpoint != pin.endpoint
            || t.source_id.is_empty() || t.source_id != pin.source_id
            || t.challenge_nonce.is_empty() || t.challenge_nonce != pin.challenge_nonce {
            reasons.insert("TRANSCRIPT_ENDPOINT_OR_CHALLENGE_MISMATCH".into());
        }
        if t.response_sha256 != *actual || t.witness_sha256 != expected.historical_witness_sha256 {
            reasons.insert("TRANSCRIPT_BYTE_OR_WITNESS_MISMATCH".into());
        }
        if !signature_valid(signed,pin) {
            reasons.insert("TRANSCRIPT_SIGNATURE_OR_KEY_INVALID".into());
        }
    }
    if a.transcript.endpoint == b.transcript.endpoint
        || a.transcript.source_id == b.transcript.source_id
        || a.transcript.challenge_nonce == b.transcript.challenge_nonce
        || a.transcript.control_root.is_empty() || b.transcript.control_root.is_empty()
        || a.transcript.operator_id.is_empty() || b.transcript.operator_id.is_empty()
        || a.transcript.administrator_id.is_empty() || b.transcript.administrator_id.is_empty()
        || a.transcript.control_root == b.transcript.control_root
        || a.transcript.operator_id == b.transcript.operator_id
        || a.transcript.administrator_id == b.transcript.administrator_id {
        reasons.insert("DECLARED_TRANSPORT_CONTROL_COLLISION".into());
    }
    Assessment {
        documentary_consistent: reasons.is_empty(),
        reasons: reasons.into_iter().collect(),
        transport_authenticated_externally: false,
        historical_custody_independent: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false,
        may_recover: false,
    }
}
