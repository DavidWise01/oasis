//! AETHER-585: signed retained-runner highwater reconciled against the exact
//! AETHER-584 receipt ordinal. A locally supplied signature, key pin, and
//! prior-head pin are not evidence of independent historical custody.
use crate::{runner_consumption_584::{self, Receipt}, sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-585/signed-runner-highwater-v1";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Highwater {
    pub schema: String,
    pub ledger_id: String,
    pub witnessed_sequence: u64,
    pub witnessed_receipt_sha256: String,
    pub predecessor_highwater_sha256: String,
    pub challenge_nonce: String,
    pub custodian_id: String,
    pub declared_control_root: String,
    pub acquisition_run_id: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedHighwater {
    pub record: Highwater,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Policy {
    pub expected_ledger_id: String,
    pub expected_custodian_id: String,
    pub expected_control_root: String,
    pub origin_control_root: String,
    pub expected_acquisition_run_id: u64,
    pub expected_challenge_nonce: String,
    pub consumed_challenge_nonces: Vec<String>,
    pub pinned_key: PublicJwk,
    pub pinned_key_sha256: String,
    pub pinned_highwater_sha256: String,
    pub pinned_predecessor_highwater_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub local_sequence: Option<u64>,
    pub witnessed_sequence: u64,
    pub independently_authenticated_custody: bool,
    pub external_historical_retention_proven: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn valid_sha(s: &str) -> bool {
    s.len()==64 && s.bytes().all(|b|b.is_ascii_hexdigit()) && s==s.to_ascii_lowercase()
}
pub fn highwater_hash(h:&Highwater)->Result<String,serde_json::Error>{
    serde_json::to_vec(h).map(|b|sha256_hex(&b))
}
pub fn assess(journal:&Path,signed:&SignedHighwater,policy:&Policy)->Verdict{
    let h=&signed.record;
    let mut reasons=Vec::new();
    if h.schema!=SCHEMA || h.ledger_id.is_empty() ||
        h.ledger_id!=policy.expected_ledger_id {
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_ID_MISMATCH".into());
    }
    if h.witnessed_sequence==0 || !valid_sha(&h.witnessed_receipt_sha256) {
        reasons.push("HIGHWATER_SEQUENCE_OR_RECEIPT_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_highwater_sha256) ||
        h.predecessor_highwater_sha256!=policy.pinned_predecessor_highwater_sha256 {
        reasons.push("HIGHWATER_PREDECESSOR_PIN_MISMATCH".into());
    }
    if h.custodian_id.is_empty() || h.custodian_id!=policy.expected_custodian_id {
        reasons.push("HIGHWATER_CUSTODIAN_ID_MISMATCH".into());
    }
    if h.declared_control_root.is_empty() ||
        policy.origin_control_root.is_empty() ||
        h.declared_control_root==policy.origin_control_root ||
        h.declared_control_root!=policy.expected_control_root {
        reasons.push("DECLARED_HIGHWATER_CONTROL_COLLISION".into());
    }
    if h.acquisition_run_id==0 ||
        h.acquisition_run_id!=policy.expected_acquisition_run_id {
        reasons.push("HIGHWATER_RUN_ID_MISMATCH".into());
    }
    if h.challenge_nonce.is_empty() ||
        h.challenge_nonce!=policy.expected_challenge_nonce ||
        policy.consumed_challenge_nonces.contains(&h.challenge_nonce) {
        reasons.push("HIGHWATER_NONCE_REPLAY_OR_MISMATCH".into());
    }
    if !valid_sha(&policy.pinned_highwater_sha256) ||
        highwater_hash(h).ok().as_deref()!=Some(policy.pinned_highwater_sha256.as_str()) {
        reasons.push("HIGHWATER_DOCUMENT_PIN_MISMATCH".into());
    }
    if !valid_sha(&policy.pinned_key_sha256) ||
        serde_json::to_vec(&policy.pinned_key).ok()
            .map(|b|sha256_hex(&b)).as_deref()!=Some(policy.pinned_key_sha256.as_str()) {
        reasons.push("HIGHWATER_CUSTODIAN_KEY_PIN_MISMATCH".into());
    }
    let signature=hex::decode(&signed.signature_hex).ok()
        .and_then(|b|Signature::from_slice(&b).ok());
    let signature_ok=match (verifying_key(&policy.pinned_key),serde_json::to_vec(h),signature){
        (Ok(key),Ok(bytes),Some(sig))=>key.verify(&bytes,&sig).is_ok(),
        _=>false,
    };
    if !signature_ok {reasons.push("HIGHWATER_SIGNATURE_INVALID".into());}
    let local_sequence=match runner_consumption_584::inspect(journal){
        Ok((count,_,_,_))=>Some(count),
        Err(e)=>{reasons.push(format!("LOCAL_CONSUMPTION_INVALID:{e}"));None},
    };
    if let Some(count)=local_sequence{
        if count<h.witnessed_sequence{
            reasons.push("RUNNER_CONSUMPTION_ROLLBACK_BELOW_HIGHWATER".into());
        } else if h.witnessed_sequence>0 {
            match fs::read(journal){
                Ok(raw)=>{
                    let ordinal=usize::try_from(h.witnessed_sequence).ok()
                        .and_then(|n|n.checked_sub(1));
                    let receipt=ordinal.and_then(|n|raw.split(|b|*b==b'\n').nth(n))
                        .and_then(|line|serde_json::from_slice::<Receipt>(line).ok());
                    if receipt.as_ref().map(|r|r.receipt_sha256.as_str()) !=
                        Some(h.witnessed_receipt_sha256.as_str()){
                        reasons.push("HISTORICAL_RUNNER_PREFIX_DIVERGENCE".into());
                    }
                }
                Err(_)=>reasons.push("LOCAL_RUNNER_READBACK_FAILED".into()),
            }
        }
    }
    Verdict {
        documentary_consistent: reasons.is_empty(),reasons,local_sequence,
        witnessed_sequence:h.witnessed_sequence,
        independently_authenticated_custody:false,
        external_historical_retention_proven:false,
        operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false,
    }
}
