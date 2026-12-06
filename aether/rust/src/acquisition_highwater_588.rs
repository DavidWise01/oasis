//! AETHER-588: signed historical highwater over AETHER-587 acquisition receipts.
//! A supplied signature and pin can qualify exact prefix parity, NOT independent
//! custody, historical preexistence, monotonic external retention or finality.
use crate::{acquisition_consumption_587::{self, Receipt}, sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-588/signed-acquisition-highwater-v1";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Highwater {
    pub schema: String,
    pub ledger_id: String,
    pub sequence: u64,
    pub receipt_sha256: String,
    pub predecessor_highwater_sha256: String,
    pub acquisition_challenge: String,
    pub witness_nonce: String,
    pub witness_id: String,
    pub witness_control_root: String,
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
    pub origin_control_root: String,
    pub expected_witness_nonce: String,
    pub previously_consumed_witness_nonces: Vec<String>,
    pub pinned_witness_key: PublicJwk,
    pub pinned_witness_key_sha256: String,
    pub pinned_highwater_sha256: String,
    pub pinned_predecessor_highwater_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub local_sequence: Option<u64>,
    pub witnessed_sequence: u64,
    pub independently_retained_highwater: bool,
    pub independent_historical_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn highwater_hash(h: &Highwater) -> Result<String, serde_json::Error> {
    serde_json::to_vec(h).map(|b| sha256_hex(&b))
}
pub fn assess(journal: &Path, signed: &SignedHighwater, policy: &Policy) -> Verdict {
    let mut reasons = Vec::new();
    let h = &signed.record;
    if h.schema != SCHEMA || h.ledger_id.is_empty() ||
        h.ledger_id != policy.expected_ledger_id {
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if h.sequence == 0 || !valid_sha(&h.receipt_sha256) {
        reasons.push("HIGHWATER_SEQUENCE_OR_RECEIPT_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_highwater_sha256) ||
        h.predecessor_highwater_sha256 != policy.pinned_predecessor_highwater_sha256 {
        reasons.push("HIGHWATER_PREDECESSOR_MISMATCH".into());
    }
    if h.witness_id.is_empty() || h.witness_id != policy.expected_witness_id {
        reasons.push("HIGHWATER_WITNESS_ID_MISMATCH".into());
    }
    if h.witness_control_root.is_empty() || policy.origin_control_root.is_empty() ||
        h.witness_control_root == policy.origin_control_root ||
        h.witness_control_root != policy.expected_witness_control_root {
        reasons.push("DECLARED_HIGHWATER_CONTROL_COLLISION".into());
    }
    if h.witness_nonce.is_empty() || h.witness_nonce != policy.expected_witness_nonce ||
        h.witness_nonce == h.acquisition_challenge ||
        policy.previously_consumed_witness_nonces.contains(&h.witness_nonce) {
        reasons.push("HIGHWATER_WITNESS_NONCE_REPLAY".into());
    }
    if !valid_sha(&policy.pinned_highwater_sha256) ||
        highwater_hash(h).ok().as_deref() != Some(policy.pinned_highwater_sha256.as_str()) {
        reasons.push("HIGHWATER_DOCUMENT_PIN_MISMATCH".into());
    }
    if !valid_sha(&policy.pinned_witness_key_sha256) ||
        serde_json::to_vec(&policy.pinned_witness_key).ok()
            .map(|b| sha256_hex(&b)).as_deref() !=
                Some(policy.pinned_witness_key_sha256.as_str()) {
        reasons.push("HIGHWATER_KEY_PIN_MISMATCH".into());
    }
    let sig = hex::decode(&signed.signature_hex).ok()
        .and_then(|b| Signature::from_slice(&b).ok());
    let valid_sig = match (verifying_key(&policy.pinned_witness_key),
        serde_json::to_vec(h), sig) {
        (Ok(key), Ok(raw), Some(sig)) => key.verify(&raw, &sig).is_ok(),
        _ => false,
    };
    if !valid_sig { reasons.push("HIGHWATER_SIGNATURE_INVALID".into()); }

    let local_sequence = match acquisition_consumption_587::inspect(journal) {
        Ok((count, _, _, _)) => Some(count),
        Err(e) => { reasons.push(format!("LOCAL_ACQUISITION_INVALID:{e}")); None },
    };
    if let Some(n) = local_sequence {
        if n < h.sequence {
            reasons.push("ACQUISITION_ROLLBACK_BELOW_HIGHWATER".into());
        } else if h.sequence > 0 {
            match fs::read(journal) {
                Ok(raw) => {
                    let ordinal = usize::try_from(h.sequence).ok()
                        .and_then(|v| v.checked_sub(1));
                    let item = ordinal.and_then(|v| raw.split(|b| *b == b'\n').nth(v))
                        .and_then(|line| serde_json::from_slice::<Receipt>(line).ok());
                    if item.as_ref().map(|r| r.receipt_sha256.as_str()) !=
                        Some(h.receipt_sha256.as_str()) {
                        reasons.push("HISTORICAL_ACQUISITION_PREFIX_DIVERGENCE".into());
                    }
                    if item.as_ref().map(|r| r.acquisition_challenge.as_str()) !=
                        Some(h.acquisition_challenge.as_str()) ||
                        h.acquisition_challenge.is_empty() {
                        reasons.push("HISTORICAL_ACQUISITION_CHALLENGE_DIVERGENCE".into());
                    }
                }
                Err(_) => reasons.push("LOCAL_ACQUISITION_READBACK_FAILED".into()),
            }
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons, local_sequence,
        witnessed_sequence: h.sequence, independently_retained_highwater: false,
        independent_historical_custody: false, operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
