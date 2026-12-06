//! AETHER-597: signed historic highwater for AETHER-596 consumption.
//! Local verification of a caller-supplied key and checkpoint is documentary;
//! external custody and historic preexistence are NOT established.
use crate::{succession_consumption_596::{self, Receipt}, sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA:&str="AETHER-597/signed-succession-consumption-highwater-v1";
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Highwater{
    pub schema:String,
    pub ledger_id:String,
    pub witnessed_sequence:u64,
    pub witnessed_receipt_sha256:String,
    pub witnessed_challenge_nonce:String,
    pub witnessed_succession_sha256:String,
    pub witnessed_successor_id:String,
    pub witnessed_successor_key_sha256:String,
    pub witnessed_epoch:u64,
    pub predecessor_highwater_sha256:String,
    pub custodian_id:String,
    pub custodian_control_root:String,
    pub checkpoint_nonce:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedHighwater{pub record:Highwater,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy{
    pub expected_ledger_id:String,
    pub expected_custodian_id:String,
    pub expected_control_root:String,
    pub originating_control_root:String,
    pub expected_checkpoint_nonce:String,
    pub consumed_checkpoint_nonces:Vec<String>,
    pub pinned_key:PublicJwk,
    pub pinned_key_sha256:String,
    pub pinned_highwater_sha256:String,
    pub pinned_predecessor_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub local_sequence:Option<u64>,
    pub witnessed_sequence:u64,
    pub independently_authenticated_custody:bool,
    pub external_historical_retention_proven:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn sha_valid(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
pub fn highwater_hash(r:&Highwater)->Result<String,serde_json::Error>{
    serde_json::to_vec(r).map(|bytes|sha256_hex(&bytes))
}
pub fn assess(journal:&Path,signed:&SignedHighwater,policy:&Policy)->Verdict{
    let h=&signed.record;
    let mut reasons=Vec::new();
    if h.schema!=SCHEMA||h.ledger_id.is_empty()||h.ledger_id!=policy.expected_ledger_id{
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_ID_MISMATCH".into());
    }
    if h.witnessed_sequence==0||!sha_valid(&h.witnessed_receipt_sha256)||
        !sha_valid(&h.witnessed_succession_sha256)||
        !sha_valid(&h.witnessed_successor_key_sha256)||
        h.witnessed_challenge_nonce.is_empty()||h.witnessed_successor_id.is_empty()||
        h.witnessed_epoch==0 {
        reasons.push("HIGHWATER_ORDINAL_OR_EVIDENCE_INVALID".into());
    }
    if !sha_valid(&policy.pinned_predecessor_sha256)||
        h.predecessor_highwater_sha256!=policy.pinned_predecessor_sha256{
        reasons.push("HIGHWATER_PREDECESSOR_PIN_MISMATCH".into());
    }
    if h.custodian_id.is_empty()||h.custodian_id!=policy.expected_custodian_id{
        reasons.push("HIGHWATER_CUSTODIAN_ID_MISMATCH".into());
    }
    if h.custodian_control_root.is_empty()||policy.originating_control_root.is_empty()||
        h.custodian_control_root==policy.originating_control_root||
        h.custodian_control_root!=policy.expected_control_root{
        reasons.push("DECLARED_HIGHWATER_CONTROL_COLLISION".into());
    }
    if h.checkpoint_nonce.is_empty()||h.checkpoint_nonce!=policy.expected_checkpoint_nonce||
        h.checkpoint_nonce==h.witnessed_challenge_nonce||
        policy.consumed_checkpoint_nonces.contains(&h.checkpoint_nonce){
        reasons.push("HIGHWATER_CHECKPOINT_NONCE_REPLAY_OR_MISMATCH".into());
    }
    if !sha_valid(&policy.pinned_highwater_sha256)||
        highwater_hash(h).ok().as_deref()!=Some(policy.pinned_highwater_sha256.as_str()){
        reasons.push("HIGHWATER_DOCUMENT_PIN_MISMATCH".into());
    }
    if !sha_valid(&policy.pinned_key_sha256)||
        serde_json::to_vec(&policy.pinned_key).ok()
          .map(|bytes|sha256_hex(&bytes)).as_deref()!=Some(policy.pinned_key_sha256.as_str()){
        reasons.push("HIGHWATER_KEY_PIN_MISMATCH".into());
    }
    let sig=hex::decode(&signed.signature_hex).ok()
        .and_then(|bytes|Signature::from_slice(&bytes).ok());
    let signature_valid=match (verifying_key(&policy.pinned_key),serde_json::to_vec(h),sig){
        (Ok(key),Ok(bytes),Some(sig))=>key.verify(&bytes,&sig).is_ok(),
        _=>false,
    };
    if !signature_valid{reasons.push("HIGHWATER_SIGNATURE_INVALID".into());}
    let local_sequence=match succession_consumption_596::inspect(journal){
        Ok((n,_,_,_))=>Some(n),
        Err(e)=>{reasons.push(format!("LOCAL_SUCCESSION_HISTORY_INVALID:{e}"));None},
    };
    if let Some(n)=local_sequence{
        if n<h.witnessed_sequence{
            reasons.push("SUCCESSION_ROLLBACK_BELOW_HIGHWATER".into());
        }else if h.witnessed_sequence>0{
            let ordinal=usize::try_from(h.witnessed_sequence).ok().and_then(|n|n.checked_sub(1));
            let historical=fs::read(journal).ok().and_then(|bytes|
                ordinal.and_then(|i|bytes.split(|b|*b==b'\n').nth(i))
                .and_then(|line|serde_json::from_slice::<Receipt>(line).ok()));
            if historical.as_ref().map(|r|r.receipt_sha256.as_str())
              !=Some(h.witnessed_receipt_sha256.as_str()){
                reasons.push("HISTORICAL_SUCCESSION_PREFIX_DIVERGENCE".into());
            }
            if historical.as_ref().map(|r|r.challenge_nonce.as_str())
              !=Some(h.witnessed_challenge_nonce.as_str()){
                reasons.push("HISTORICAL_SUCCESSION_CHALLENGE_DIVERGENCE".into());
            }
            if historical.as_ref().map(|r|r.succession_record_sha256.as_str())
              !=Some(h.witnessed_succession_sha256.as_str()){
                reasons.push("HISTORICAL_SUCCESSION_RECORD_DIVERGENCE".into());
            }
            if historical.as_ref().map(|r|r.successor_id.as_str())
              !=Some(h.witnessed_successor_id.as_str())||
              historical.as_ref().map(|r|r.successor_key_sha256.as_str())
              !=Some(h.witnessed_successor_key_sha256.as_str())||
              historical.as_ref().map(|r|r.epoch)!=Some(h.witnessed_epoch){
                reasons.push("HISTORICAL_SUCCESSOR_IDENTITY_DIVERGENCE".into());
            }
        }
    }
    Verdict{
        documentary_consistent:reasons.is_empty(),reasons,local_sequence,
        witnessed_sequence:h.witnessed_sequence,
        independently_authenticated_custody:false,
        external_historical_retention_proven:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false,
    }
}
