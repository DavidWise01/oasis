//! AETHER-573: signed external journal-prefix witness reconciliation.
//! A caller-supplied witness and trust anchor cannot prove independent custody.
//! Software qualification remains documentary; operational authority is HOLD.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::external_acquisition_572::{self, Receipt};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-573/signed-prefix-witness-v1";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Witness {
    pub schema: String,
    pub ledger_id: String,
    pub witnessed_sequence: u64,
    pub witnessed_head_sha256: String,
    pub predecessor_witness_sha256: String,
    pub challenge_nonce: String,
    pub custodian_id: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedWitness {
    pub witness: Witness,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Policy {
    pub ledger_id: String,
    pub expected_custodian_id: String,
    pub pinned_custodian_key_sha256: String,
    pub custodian_key: PublicJwk,
    pub pinned_witness_sha256: String,
    pub pinned_predecessor_witness_sha256: String,
    pub consumed_challenge_nonces: Vec<String>,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub local_sequence: Option<u64>,
    pub witnessed_sequence: u64,
    pub independent_historical_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn witness_hash(w: &Witness) -> Result<String, serde_json::Error> {
    serde_json::to_vec(w).map(|raw| sha256_hex(&raw))
}
pub fn assess(ledger: &Path, signed: &SignedWitness, policy: &Policy) -> Verdict {
    let mut reasons = Vec::<String>::new();
    let w = &signed.witness;
    if w.schema != SCHEMA { reasons.push("WITNESS_SCHEMA_MISMATCH".into()); }
    if w.ledger_id.is_empty() || w.ledger_id != policy.ledger_id {
        reasons.push("WITNESS_LEDGER_ID_MISMATCH".into());
    }
    if w.witnessed_sequence == 0 || !valid_sha(&w.witnessed_head_sha256) {
        reasons.push("WITNESS_PREFIX_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_witness_sha256)
        || w.predecessor_witness_sha256 != policy.pinned_predecessor_witness_sha256 {
        reasons.push("WITNESS_PREDECESSOR_MISMATCH".into());
    }
    if w.challenge_nonce.is_empty()
        || policy.consumed_challenge_nonces.contains(&w.challenge_nonce) {
        reasons.push("WITNESS_NONCE_REPLAY".into());
    }
    if w.custodian_id.is_empty() || w.custodian_id != policy.expected_custodian_id {
        reasons.push("WITNESS_CUSTODIAN_ID_MISMATCH".into());
    }
    let witness_digest = witness_hash(w).ok();
    if !valid_sha(&policy.pinned_witness_sha256)
        || witness_digest.as_deref() != Some(policy.pinned_witness_sha256.as_str()) {
        reasons.push("WITNESS_EXTERNAL_PIN_MISMATCH".into());
    }
    let key_digest = serde_json::to_vec(&policy.custodian_key)
        .ok().map(|raw| sha256_hex(&raw));
    if !valid_sha(&policy.pinned_custodian_key_sha256)
        || key_digest.as_deref() != Some(policy.pinned_custodian_key_sha256.as_str()) {
        reasons.push("WITNESS_KEY_PIN_MISMATCH".into());
    }
    let signature = hex::decode(&signed.signature_hex).ok()
        .and_then(|raw| Signature::from_slice(&raw).ok());
    let payload = serde_json::to_vec(w);
    let signature_ok = match (verifying_key(&policy.custodian_key), payload, signature) {
        (Ok(key), Ok(bytes), Some(sig)) => key.verify(&bytes, &sig).is_ok(),
        _ => false,
    };
    if !signature_ok { reasons.push("WITNESS_SIGNATURE_INVALID".into()); }
    let local_sequence = match external_acquisition_572::inspect(ledger) {
        Ok((n, _, _, _)) => Some(n),
        Err(e) => {
            reasons.push(format!("LOCAL_JOURNAL_INVALID:{e}"));
            None
        }
    };
    if let Some(n) = local_sequence {
        if n < w.witnessed_sequence {
            reasons.push("JOURNAL_ROLLBACK_BELOW_WITNESSED_SEQUENCE".into());
        } else if w.witnessed_sequence > 0 {
            // 572::inspect already authenticates the complete locally retained chain.
            // Select the exact historical ordinal, not the current successor head.
            match fs::read(ledger) {
                Ok(raw) => {
                    let ordinal = usize::try_from(w.witnessed_sequence).ok()
                        .and_then(|i| i.checked_sub(1));
                    let line = ordinal.and_then(|i| raw.split(|b| *b == b'\n').nth(i));
                    let receipt = line.and_then(|bytes| serde_json::from_slice::<Receipt>(bytes).ok());
                    if receipt.as_ref().map(|r| r.receipt_sha256.as_str())
                        != Some(w.witnessed_head_sha256.as_str()) {
                        reasons.push("WITNESSED_PREFIX_DIVERGENCE".into());
                    }
                }
                Err(_) => reasons.push("LOCAL_JOURNAL_READBACK_FAILED".into()),
            }
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(),
        reasons, local_sequence, witnessed_sequence: w.witnessed_sequence,
        independent_historical_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
