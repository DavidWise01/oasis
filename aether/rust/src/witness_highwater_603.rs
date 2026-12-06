//! AETHER-603: signed historical prefix checkpoint for AETHER-602 witness
//! consumption. Signature/key pins remain caller-supplied, not proof of
//! independent retention or operational finality.
use crate::{witness_consumption_602::{self,Receipt},sha256_hex,verifying_key,PublicJwk};
use p256::ecdsa::{signature::Verifier,Signature};
use serde::{Deserialize,Serialize};
use std::{fs,path::Path};

pub const SCHEMA:&str="AETHER-603/signed-witness-consumption-highwater-v1";
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Highwater {
    pub schema:String,pub ledger_id:String,pub sequence:u64,
    pub receipt_sha256:String,pub challenge_nonce:String,
    pub witness_id:String,pub witness_epoch:u64,
    pub signed_enrollment_sha256:String,pub enrollment_record_sha256:String,
    pub frozen_highwater_sha256:String,pub predecessor_enrollment_sha256:String,
    pub predecessor_highwater_sha256:String,
    pub custodian_id:String,pub custodian_control_root:String,pub checkpoint_nonce:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedHighwater{pub record:Highwater,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy{
    pub expected_ledger_id:String,pub expected_custodian_id:String,
    pub expected_control_root:String,pub originating_control_root:String,
    pub expected_checkpoint_nonce:String,pub consumed_checkpoint_nonces:Vec<String>,
    pub pinned_key:PublicJwk,pub pinned_key_sha256:String,
    pub pinned_highwater_sha256:String,pub pinned_predecessor_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,pub reasons:Vec<String>,
    pub observed_sequence:Option<u64>,pub witnessed_sequence:u64,
    pub independent_historical_custody:bool,pub operational_authority:String,
    pub physical_act_allowed:bool,pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
pub fn highwater_hash(h:&Highwater)->Result<String,serde_json::Error>{
    serde_json::to_vec(h).map(|raw|sha256_hex(&raw))
}
pub fn assess(journal:&Path,signed:&SignedHighwater,policy:&Policy)->Verdict{
    let h=&signed.record;
    let mut reasons=Vec::new();
    if h.schema!=SCHEMA||h.ledger_id.is_empty()||h.ledger_id!=policy.expected_ledger_id{
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if h.sequence==0||!valid_sha(&h.receipt_sha256)||h.challenge_nonce.is_empty()||
       h.witness_id.is_empty()||h.witness_epoch==0||
       !valid_sha(&h.signed_enrollment_sha256)||
       !valid_sha(&h.enrollment_record_sha256)||
       !valid_sha(&h.frozen_highwater_sha256)||
       !valid_sha(&h.predecessor_enrollment_sha256){
        reasons.push("HIGHWATER_ORDINAL_OR_BINDING_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_sha256)||
       h.predecessor_highwater_sha256!=policy.pinned_predecessor_sha256{
        reasons.push("HIGHWATER_PREDECESSOR_MISMATCH".into());
    }
    if h.custodian_id.is_empty()||h.custodian_id!=policy.expected_custodian_id{
        reasons.push("CUSTODIAN_IDENTITY_MISMATCH".into());
    }
    if h.custodian_control_root.is_empty()||policy.originating_control_root.is_empty()||
       h.custodian_control_root==policy.originating_control_root||
       h.custodian_control_root!=policy.expected_control_root{
        reasons.push("CUSTODIAN_CONTROL_COLLISION".into());
    }
    if h.checkpoint_nonce.is_empty()||h.checkpoint_nonce!=policy.expected_checkpoint_nonce||
       h.checkpoint_nonce==h.challenge_nonce||
       policy.consumed_checkpoint_nonces.contains(&h.checkpoint_nonce){
        reasons.push("CHECKPOINT_CHALLENGE_REPLAY".into());
    }
    if !valid_sha(&policy.pinned_highwater_sha256)||
       highwater_hash(h).ok().as_deref()!=Some(policy.pinned_highwater_sha256.as_str()){
        reasons.push("HIGHWATER_DOCUMENT_PIN_MISMATCH".into());
    }
    if !valid_sha(&policy.pinned_key_sha256)||
       serde_json::to_vec(&policy.pinned_key).ok()
        .map(|b|sha256_hex(&b)).as_deref()!=Some(policy.pinned_key_sha256.as_str()){
        reasons.push("CUSTODIAN_KEY_PIN_MISMATCH".into());
    }
    let sig=hex::decode(&signed.signature_hex).ok()
        .and_then(|b|Signature::from_slice(&b).ok());
    match (verifying_key(&policy.pinned_key),serde_json::to_vec(h),sig){
        (Ok(k),Ok(b),Some(s)) if k.verify(&b,&s).is_ok()=>{},
        _=>reasons.push("HIGHWATER_SIGNATURE_INVALID".into()),
    }
    let observed_sequence=match witness_consumption_602::inspect(journal){
        Ok((n,_,_,_))=>Some(n),
        Err(e)=>{reasons.push(format!("CONSUMPTION_HISTORY_INVALID:{e}"));None},
    };
    if let Some(n)=observed_sequence{
        if n<h.sequence{
            reasons.push("HISTORICAL_ROLLBACK_BELOW_HIGHWATER".into());
        }else if h.sequence>0{
            let idx=usize::try_from(h.sequence).ok().and_then(|n|n.checked_sub(1));
            let past=fs::read(journal).ok().and_then(|raw|
                idx.and_then(|i|raw.split(|b|*b==b'\n').nth(i))
                    .and_then(|line|serde_json::from_slice::<Receipt>(line).ok()));
            if past.as_ref().map(|r|r.receipt_sha256.as_str())
                !=Some(h.receipt_sha256.as_str()){
                reasons.push("HISTORICAL_RECEIPT_DIVERGENCE".into());
            }
            if past.as_ref().map(|r|r.challenge_nonce.as_str())
                !=Some(h.challenge_nonce.as_str()){
                reasons.push("HISTORICAL_CHALLENGE_DIVERGENCE".into());
            }
            if past.as_ref().map(|r|(&r.witness_id,r.witness_epoch))
                !=Some((&h.witness_id,h.witness_epoch)){
                reasons.push("HISTORICAL_WITNESS_IDENTITY_DIVERGENCE".into());
            }
            if past.as_ref().map(|r|(
                &r.signed_enrollment_sha256,&r.enrollment_record_sha256))
                !=Some((&h.signed_enrollment_sha256,&h.enrollment_record_sha256)){
                reasons.push("HISTORICAL_ENROLLMENT_DIVERGENCE".into());
            }
            if past.as_ref().map(|r|(
                &r.frozen_highwater_sha256,&r.predecessor_enrollment_sha256))
                !=Some((&h.frozen_highwater_sha256,&h.predecessor_enrollment_sha256)){
                reasons.push("HISTORICAL_HIGHWATER_ANCESTRY_DIVERGENCE".into());
            }
        }
    }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        observed_sequence,witnessed_sequence:h.sequence,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
