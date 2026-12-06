//! AETHER-600: signed historical highwater for AETHER-599 acquisition receipts.
//! Checks historical ordinal and exact challenge/enrollment/source commitments.
//! The trust pin and historical checkpoint are caller supplied, not proof of
//! independent retention, network acquisition, finality or physical authority.
use crate::{frozen_acquisition_599::{self, Receipt}, sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-600/signed-acquisition-highwater-v1";
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Highwater {
    pub schema: String,
    pub ledger_id: String,
    pub sequence: u64,
    pub receipt_sha256: String,
    pub acquisition_challenge: String,
    pub signed_enrollment_sha256: String,
    pub enrollment_record_sha256: String,
    pub acquired_highwater_sha256: String,
    pub witness_checkpoint_sha256: String,
    pub predecessor_highwater_sha256: String,
    pub witness_id: String,
    pub witness_control_root: String,
    pub witness_nonce: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedHighwater {
    pub record: Highwater,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Policy {
    pub expected_ledger_id: String,
    pub expected_witness_id: String,
    pub expected_witness_control_root: String,
    pub originating_control_root: String,
    pub expected_witness_nonce: String,
    pub consumed_witness_nonces: Vec<String>,
    pub pinned_witness_key: PublicJwk,
    pub pinned_witness_key_sha256: String,
    pub pinned_highwater_sha256: String,
    pub pinned_predecessor_highwater_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub observed_sequence: Option<u64>,
    pub witnessed_sequence: u64,
    pub independently_retained: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn highwater_hash(h: &Highwater) -> Result<String, serde_json::Error> {
    serde_json::to_vec(h).map(|v| sha256_hex(&v))
}
pub fn assess(journal: &Path, signed: &SignedHighwater, policy: &Policy) -> Verdict {
    let h = &signed.record;
    let mut reasons = Vec::new();
    if h.schema != SCHEMA || h.ledger_id.is_empty() ||
        h.ledger_id != policy.expected_ledger_id {
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if h.sequence == 0 || !valid_sha(&h.receipt_sha256) ||
        h.acquisition_challenge.is_empty() ||
        !valid_sha(&h.signed_enrollment_sha256) ||
        !valid_sha(&h.enrollment_record_sha256) ||
        !valid_sha(&h.acquired_highwater_sha256) ||
        !valid_sha(&h.witness_checkpoint_sha256) {
        reasons.push("HIGHWATER_SEQUENCE_OR_EVIDENCE_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_highwater_sha256) ||
        h.predecessor_highwater_sha256 != policy.pinned_predecessor_highwater_sha256 {
        reasons.push("HIGHWATER_PREDECESSOR_MISMATCH".into());
    }
    if h.witness_id.is_empty() || h.witness_id != policy.expected_witness_id {
        reasons.push("HIGHWATER_WITNESS_ID_MISMATCH".into());
    }
    if h.witness_control_root.is_empty() || policy.originating_control_root.is_empty() ||
        h.witness_control_root == policy.originating_control_root ||
        h.witness_control_root != policy.expected_witness_control_root {
        reasons.push("DECLARED_WITNESS_CONTROL_COLLISION".into());
    }
    if h.witness_nonce.is_empty() || h.witness_nonce != policy.expected_witness_nonce ||
        h.witness_nonce == h.acquisition_challenge ||
        policy.consumed_witness_nonces.contains(&h.witness_nonce) {
        reasons.push("WITNESS_NONCE_REPLAY_OR_MISMATCH".into());
    }
    if !valid_sha(&policy.pinned_highwater_sha256) ||
        highwater_hash(h).ok().as_deref() != Some(policy.pinned_highwater_sha256.as_str()) {
        reasons.push("HIGHWATER_RECORD_PIN_MISMATCH".into());
    }
    if !valid_sha(&policy.pinned_witness_key_sha256) ||
        serde_json::to_vec(&policy.pinned_witness_key).ok()
            .map(|v| sha256_hex(&v)).as_deref() !=
                Some(policy.pinned_witness_key_sha256.as_str()) {
        reasons.push("HIGHWATER_WITNESS_KEY_PIN_MISMATCH".into());
    }
    let sig = hex::decode(&signed.signature_hex).ok()
        .and_then(|v| Signature::from_slice(&v).ok());
    let signature_good = match (
        verifying_key(&policy.pinned_witness_key), serde_json::to_vec(h), sig,
    ) {
        (Ok(key), Ok(data), Some(sig)) => key.verify(&data, &sig).is_ok(),
        _ => false,
    };
    if !signature_good { reasons.push("HIGHWATER_SIGNATURE_INVALID".into()); }
    let observed_sequence = match frozen_acquisition_599::inspect(journal) {
        Ok((n, _, _, _)) => Some(n),
        Err(e) => { reasons.push(format!("ACQUISITION_HISTORY_INVALID:{e}")); None },
    };
    if let Some(n) = observed_sequence {
        if n < h.sequence {
            reasons.push("ACQUISITION_ROLLBACK_BELOW_HIGHWATER".into());
        } else if h.sequence > 0 {
            let index = usize::try_from(h.sequence).ok().and_then(|n| n.checked_sub(1));
            let historical = fs::read(journal).ok().and_then(|data| {
                index.and_then(|i| data.split(|b| *b == b'\n').nth(i))
                    .and_then(|line| serde_json::from_slice::<Receipt>(line).ok())
            });
            if historical.as_ref().map(|r| r.receipt_sha256.as_str())
                != Some(h.receipt_sha256.as_str()) {
                reasons.push("HISTORICAL_ACQUISITION_PREFIX_DIVERGENCE".into());
            }
            if historical.as_ref().map(|r| r.acquisition_challenge.as_str())
                != Some(h.acquisition_challenge.as_str()) {
                reasons.push("HISTORICAL_ACQUISITION_CHALLENGE_DIVERGENCE".into());
            }
            if historical.as_ref().map(|r| (
                r.signed_enrollment_sha256.as_str(), r.enrollment_record_sha256.as_str(),
            )) != Some((
                h.signed_enrollment_sha256.as_str(), h.enrollment_record_sha256.as_str(),
            )) {
                reasons.push("HISTORICAL_ENROLLMENT_BINDING_DIVERGENCE".into());
            }
            if historical.as_ref().map(|r| (
                r.acquired_highwater_sha256.as_str(), r.witness_checkpoint_sha256.as_str(),
            )) != Some((
                h.acquired_highwater_sha256.as_str(), h.witness_checkpoint_sha256.as_str(),
            )) {
                reasons.push("HISTORICAL_SOURCE_HIGHWATER_DIVERGENCE".into());
            }
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons, observed_sequence,
        witnessed_sequence: h.sequence, independently_retained: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
