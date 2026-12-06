//! AETHER-591: signed historical highwater for AETHER-590's two-runner journal.
//! Verifies a frozen prefix, specific challenges and exact historic receipt bytes.
//! The trust pin is caller-supplied: this cannot prove independently held history.
use crate::{cross_runner_enrollment_590::{self, Receipt},
    sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-591/signed-cross-runner-highwater-v1";
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Highwater {
    pub schema: String,
    pub ledger_id: String,
    pub witnessed_sequence: u64,
    pub witnessed_receipt_sha256: String,
    pub witnessed_challenge_a: String,
    pub witnessed_challenge_b: String,
    pub predecessor_highwater_sha256: String,
    pub custodian_id: String,
    pub custodian_control_root: String,
    pub checkpoint_nonce: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SignedHighwater {
    pub record: Highwater,
    pub signature_hex: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Policy {
    pub expected_ledger_id: String,
    pub expected_custodian_id: String,
    pub expected_custodian_control_root: String,
    pub originating_control_root: String,
    pub expected_checkpoint_nonce: String,
    pub previously_consumed_nonces: Vec<String>,
    pub pinned_custodian_key: PublicJwk,
    pub pinned_custodian_key_sha256: String,
    pub pinned_highwater_sha256: String,
    pub pinned_predecessor_sha256: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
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
fn valid_hash(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
pub fn highwater_hash(record: &Highwater) -> Result<String, serde_json::Error> {
    serde_json::to_vec(record).map(|raw| sha256_hex(&raw))
}
pub fn assess(journal: &Path, signed: &SignedHighwater, policy: &Policy) -> Verdict {
    let record = &signed.record;
    let mut reasons = Vec::new();
    if record.schema != SCHEMA || record.ledger_id.is_empty() ||
        record.ledger_id != policy.expected_ledger_id {
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if record.witnessed_sequence == 0 || !valid_hash(&record.witnessed_receipt_sha256) ||
        record.witnessed_challenge_a.is_empty() || record.witnessed_challenge_b.is_empty() ||
        record.witnessed_challenge_a == record.witnessed_challenge_b {
        reasons.push("HIGHWATER_ORDINAL_OR_CHALLENGES_INVALID".into());
    }
    if !valid_hash(&policy.pinned_predecessor_sha256) ||
        record.predecessor_highwater_sha256 != policy.pinned_predecessor_sha256 {
        reasons.push("HIGHWATER_PREDECESSOR_MISMATCH".into());
    }
    if record.custodian_id.is_empty() ||
        record.custodian_id != policy.expected_custodian_id {
        reasons.push("HIGHWATER_CUSTODIAN_ID_MISMATCH".into());
    }
    if record.custodian_control_root.is_empty() ||
        policy.originating_control_root.is_empty() ||
        record.custodian_control_root == policy.originating_control_root ||
        record.custodian_control_root != policy.expected_custodian_control_root {
        reasons.push("DECLARED_CUSTODIAN_CONTROL_COLLISION".into());
    }
    if record.checkpoint_nonce.is_empty() ||
        record.checkpoint_nonce != policy.expected_checkpoint_nonce ||
        record.checkpoint_nonce == record.witnessed_challenge_a ||
        record.checkpoint_nonce == record.witnessed_challenge_b ||
        policy.previously_consumed_nonces.contains(&record.checkpoint_nonce) {
        reasons.push("HIGHWATER_CHECKPOINT_NONCE_REPLAY".into());
    }
    if !valid_hash(&policy.pinned_highwater_sha256) ||
        highwater_hash(record).ok().as_deref() != Some(policy.pinned_highwater_sha256.as_str()) {
        reasons.push("HIGHWATER_RECORD_PIN_MISMATCH".into());
    }
    if !valid_hash(&policy.pinned_custodian_key_sha256) ||
        serde_json::to_vec(&policy.pinned_custodian_key).ok()
            .map(|bytes| sha256_hex(&bytes)).as_deref() !=
            Some(policy.pinned_custodian_key_sha256.as_str()) {
        reasons.push("HIGHWATER_CUSTODIAN_KEY_PIN_MISMATCH".into());
    }
    let signature = hex::decode(&signed.signature_hex).ok()
        .and_then(|bytes| Signature::from_slice(&bytes).ok());
    let signature_ok = match (verifying_key(&policy.pinned_custodian_key),
        serde_json::to_vec(record), signature) {
        (Ok(key), Ok(bytes), Some(sig)) => key.verify(&bytes, &sig).is_ok(),
        _ => false,
    };
    if !signature_ok { reasons.push("HIGHWATER_SIGNATURE_INVALID".into()); }
    let observed_sequence = match cross_runner_enrollment_590::inspect(journal) {
        Ok((count, _, _)) => Some(count),
        Err(e) => { reasons.push(format!("CROSS_RUNNER_JOURNAL_INVALID:{e}")); None },
    };
    if let Some(count) = observed_sequence {
        if count < record.witnessed_sequence {
            reasons.push("CROSS_RUNNER_ROLLBACK_BELOW_HIGHWATER".into());
        } else if record.witnessed_sequence > 0 {
            let ordinal = usize::try_from(record.witnessed_sequence).ok()
                .and_then(|n| n.checked_sub(1));
            let receipt = fs::read(journal).ok()
                .and_then(|bytes| ordinal.and_then(|i|
                    bytes.split(|c| *c == b'\n').nth(i)
                        .and_then(|line| serde_json::from_slice::<Receipt>(line).ok())));
            if receipt.as_ref().map(|r| r.receipt_sha256.as_str()) !=
                Some(record.witnessed_receipt_sha256.as_str()) {
                reasons.push("HISTORICAL_CROSS_RUNNER_PREFIX_DIVERGENCE".into());
            }
            if receipt.as_ref().map(|r| (r.challenge_a.as_str(), r.challenge_b.as_str()))
                != Some((record.witnessed_challenge_a.as_str(),
                         record.witnessed_challenge_b.as_str())) {
                reasons.push("HISTORICAL_RUNNER_CHALLENGE_DIVERGENCE".into());
            }
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(), reasons,
        observed_sequence, witnessed_sequence: record.witnessed_sequence,
        independently_retained: false, operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
