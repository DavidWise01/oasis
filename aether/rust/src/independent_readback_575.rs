//! AETHER-575: two-source signed readback comparison and rollback challenge.
//! Source-control assertions are caller supplied. Matching signed bytes do NOT
//! establish an independently administered custodian or rollback-proof finality.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::external_succession_573::{self, SignedWitness, Policy as WitnessPolicy};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::fs;
use std::path::Path;

pub const SCHEMA: &str = "AETHER-575/signed-source-readback-v1";
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SourceReceipt {
    pub schema: String,
    pub source_id: String,
    pub administrator_id: String,
    pub operator_id: String,
    pub control_root: String,
    pub challenge_nonce: String,
    pub witness_bytes_sha256: String,
    pub historical_witness_sha256: String,
    pub signed_observation_sha256: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SignedSourceReceipt {
    pub receipt: SourceReceipt,
    pub signature_hex: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SourcePolicy {
    pub expected_source_id: String,
    pub pinned_key_sha256: String,
    pub source_key: PublicJwk,
    pub expected_challenge_nonce: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Assessment {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_hash(s: &str) -> bool {
    s.len()==64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s==s.to_ascii_lowercase()
}
pub fn receipt_hash(r: &SourceReceipt) -> Result<String, String> {
    serde_json::to_vec(r).map(|b| sha256_hex(&b)).map_err(|_| "SOURCE_RECEIPT_SERIALIZATION_FAILED".into())
}
fn verify_source(receipt: &SignedSourceReceipt, policy: &SourcePolicy) -> bool {
    let pin = serde_json::to_vec(&policy.source_key).ok().map(|b| sha256_hex(&b));
    if !valid_hash(&policy.pinned_key_sha256)
        || pin.as_deref()!=Some(policy.pinned_key_sha256.as_str()) {
        return false;
    }
    let sig = hex::decode(&receipt.signature_hex).ok()
        .and_then(|b| Signature::from_slice(&b).ok());
    match (verifying_key(&policy.source_key), serde_json::to_vec(&receipt.receipt), sig) {
        (Ok(k), Ok(raw), Some(s)) => k.verify(&raw,&s).is_ok(),
        _ => false,
    }
}
/// Verifies two separately supplied readback files and two signed source receipts,
/// then compares their historical commitment to the local AETHER-573 chain.
/// This DOES NOT perform network acquisition or prove external source independence.
pub fn assess(
    ledger: &Path,
    witness_a: &Path,
    witness_b: &Path,
    signed_a: &SignedSourceReceipt,
    signed_b: &SignedSourceReceipt,
    source_a: &SourcePolicy,
    source_b: &SourcePolicy,
    historical_policy: &WitnessPolicy,
) -> Assessment {
    let mut problems = BTreeSet::<String>::new();
    let bytes_a = fs::read(witness_a);
    let bytes_b = fs::read(witness_b);
    if bytes_a.is_err() || bytes_b.is_err() {
        problems.insert("WITNESS_SOURCE_BYTES_UNAVAILABLE".into());
    }
    let hashes = bytes_a.as_ref().ok().zip(bytes_b.as_ref().ok())
        .map(|(a,b)| (sha256_hex(a),sha256_hex(b)));
    if let Some((a,b)) = &hashes {
        if a != b { problems.insert("SOURCE_BYTE_DIVERGENCE".into()); }
    }
    for (signed,policy) in [(signed_a,source_a),(signed_b,source_b)] {
        let r = &signed.receipt;
        if r.schema != SCHEMA || r.source_id.is_empty()
            || r.source_id != policy.expected_source_id
            || r.challenge_nonce.is_empty()
            || r.challenge_nonce != policy.expected_challenge_nonce {
            problems.insert("SOURCE_IDENTITY_OR_CHALLENGE_MISMATCH".into());
        }
        if !valid_hash(&r.signed_observation_sha256)
            || !valid_hash(&r.witness_bytes_sha256)
            || !valid_hash(&r.historical_witness_sha256) {
            problems.insert("SOURCE_COMMITMENT_MALFORMED".into());
        }
        if !verify_source(signed,policy) {
            problems.insert("SOURCE_RECEIPT_SIGNATURE_OR_KEY_INVALID".into());
        }
    }
    if source_a.expected_source_id == source_b.expected_source_id
        || source_a.expected_challenge_nonce == source_b.expected_challenge_nonce
        || signed_a.receipt.control_root.is_empty()
        || signed_b.receipt.control_root.is_empty()
        || signed_a.receipt.operator_id.is_empty()
        || signed_b.receipt.operator_id.is_empty()
        || signed_a.receipt.administrator_id.is_empty()
        || signed_b.receipt.administrator_id.is_empty()
        || signed_a.receipt.control_root == signed_b.receipt.control_root
        || signed_a.receipt.operator_id == signed_b.receipt.operator_id
        || signed_a.receipt.administrator_id == signed_b.receipt.administrator_id {
        problems.insert("DECLARED_SOURCE_CONTROL_COLLISION".into());
    }
    if let Some((a,b)) = &hashes {
        if signed_a.receipt.witness_bytes_sha256 != *a
            || signed_b.receipt.witness_bytes_sha256 != *b {
            problems.insert("SIGNED_SOURCE_BYTES_MISMATCH".into());
        }
    }
    if signed_a.receipt.historical_witness_sha256
        != signed_b.receipt.historical_witness_sha256 {
        problems.insert("HISTORICAL_WITNESS_DIVERGENCE".into());
    }
    let signed_witness = bytes_a.as_ref().ok().and_then(|raw|
        serde_json::from_slice::<SignedWitness>(raw).ok());
    match signed_witness {
        None => { problems.insert("HISTORICAL_WITNESS_NOT_DECODED".into()); }
        Some(witness) => {
            let digest=external_succession_573::witness_hash(&witness.witness).ok();
            if digest.as_deref()!=Some(signed_a.receipt.historical_witness_sha256.as_str()) {
                problems.insert("HISTORICAL_WITNESS_DIGEST_MISMATCH".into());
            }
            let historical=external_succession_573::assess(ledger,&witness,historical_policy);
            for reason in historical.reasons {
                problems.insert(format!("HISTORICAL_PREFIX:{reason}"));
            }
        }
    }
    Assessment {
        documentary_consistent: problems.is_empty(),
        reasons: problems.into_iter().collect(),
        independently_authenticated_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
