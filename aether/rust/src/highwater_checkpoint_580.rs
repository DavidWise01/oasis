//! AETHER-580: signed historical highwater vs exact local consumption prefix.
//! Caller-provided pins, signatures and a reconstructed local journal cannot
//! demonstrate separately administered historical retention. Authority HOLD.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::enrollment_consumption_579::{self, Receipt};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-580/signed-consumption-highwater-v1";
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Highwater {
    pub schema: String,
    pub ledger_id: String,
    pub sequence: u64,
    pub head_sha256: String,
    pub predecessor_highwater_sha256: String,
    pub challenge_nonce: String,
    pub witness_id: String,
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
    pub pinned_witness_key: PublicJwk,
    pub pinned_witness_key_sha256: String,
    pub pinned_highwater_sha256: String,
    pub pinned_predecessor_highwater_sha256: String,
    pub expected_challenge_nonce: String,
    pub consumed_challenge_nonces: Vec<String>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub local_sequence: Option<u64>,
    pub witnessed_sequence: u64,
    pub independently_retained_highwater: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_hash(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) &&
        s == s.to_ascii_lowercase()
}
pub fn highwater_hash(h: &Highwater) -> Result<String, serde_json::Error> {
    serde_json::to_vec(h).map(|v| sha256_hex(&v))
}
pub fn assess(journal: &Path, signed: &SignedHighwater, policy: &Policy) -> Verdict {
    let mut reasons = Vec::new();
    let h = &signed.record;
    if h.schema != SCHEMA || h.ledger_id.is_empty() ||
        h.ledger_id != policy.expected_ledger_id {
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if h.sequence == 0 || !valid_hash(&h.head_sha256) {
        reasons.push("HIGHWATER_ORDINAL_OR_HEAD_INVALID".into());
    }
    if !valid_hash(&policy.pinned_predecessor_highwater_sha256) ||
        h.predecessor_highwater_sha256 != policy.pinned_predecessor_highwater_sha256 {
        reasons.push("HIGHWATER_PREDECESSOR_MISMATCH".into());
    }
    if h.witness_id.is_empty() || h.witness_id != policy.expected_witness_id {
        reasons.push("HIGHWATER_WITNESS_ID_MISMATCH".into());
    }
    if h.challenge_nonce.is_empty() || h.challenge_nonce != policy.expected_challenge_nonce ||
        policy.consumed_challenge_nonces.contains(&h.challenge_nonce) {
        reasons.push("HIGHWATER_NONCE_ABSENT_OR_REPLAYED".into());
    }
    let digest = highwater_hash(h).ok();
    if !valid_hash(&policy.pinned_highwater_sha256) ||
        digest.as_deref() != Some(policy.pinned_highwater_sha256.as_str()) {
        reasons.push("HIGHWATER_DOCUMENT_PIN_MISMATCH".into());
    }
    let key_hash = serde_json::to_vec(&policy.pinned_witness_key)
        .ok().map(|raw| sha256_hex(&raw));
    if !valid_hash(&policy.pinned_witness_key_sha256) ||
        key_hash.as_deref() != Some(policy.pinned_witness_key_sha256.as_str()) {
        reasons.push("HIGHWATER_WITNESS_KEY_PIN_MISMATCH".into());
    }
    let signature = hex::decode(&signed.signature_hex).ok()
        .and_then(|bytes| Signature::from_slice(&bytes).ok());
    let signature_ok = match (verifying_key(&policy.pinned_witness_key),
        serde_json::to_vec(h), signature) {
        (Ok(key), Ok(message), Some(sig)) => key.verify(&message, &sig).is_ok(),
        _ => false,
    };
    if !signature_ok { reasons.push("HIGHWATER_SIGNATURE_INVALID".into()); }
    let local_sequence = match enrollment_consumption_579::inspect(journal) {
        Ok((n, _, _, _)) => Some(n),
        Err(e) => { reasons.push(format!("LOCAL_CONSUMPTION_INVALID:{e}")); None }
    };
    if let Some(n) = local_sequence {
        if n < h.sequence {
            reasons.push("CONSUMPTION_ROLLBACK_BELOW_HIGHWATER".into());
        } else if h.sequence > 0 {
            match fs::read(journal) {
                Ok(raw) => {
                    let target = usize::try_from(h.sequence).ok().and_then(|v| v.checked_sub(1));
                    let line = target.and_then(|i| raw.split(|b| *b == b'\n').nth(i));
                    let receipt = line.and_then(|x| serde_json::from_slice::<Receipt>(x).ok());
                    if receipt.as_ref().map(|r| r.receipt_sha256.as_str()) !=
                        Some(h.head_sha256.as_str()) {
                        reasons.push("HISTORICAL_HIGHWATER_PREFIX_DIVERGENCE".into());
                    }
                }
                Err(_) => reasons.push("LOCAL_CONSUMPTION_READBACK_FAILED".into()),
            }
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons, local_sequence,
        witnessed_sequence: h.sequence, independently_retained_highwater: false,
        operational_authority: "HOLD".into(), physical_act_allowed: false, may_recover: false,
    }
}
