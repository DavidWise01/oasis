//! AETHER-618: signed highwater over the AETHER-617 successor-custodian
//! consumption journal. Historical pins are caller supplied, never proof
//! of independent custody. No operational release or recovery.
use crate::{successor_custodian_consumption_617::{self,Receipt},
    sha256_hex,verifying_key,PublicJwk};
use p256::ecdsa::{signature::Verifier,Signature};
use serde::{Deserialize,Serialize};
use std::{fs,path::Path};
pub const SCHEMA:&str="AETHER-618/signed-successor-custodian-consumption-highwater-v1";

#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Highwater{
    pub schema:String,
    pub ledger_id:String,
    pub ordinal:u64,
    pub receipt_sha256:String,
    pub consumption_challenge:String,
    pub enrollment_record_sha256:String,
    pub signed_enrollment_bytes_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub predecessor_highwater_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub predecessor_custodian_id:String,
    pub predecessor_custodian_key_sha256:String,
    pub historical_receipt_sha256:String,
    pub source_ordinal:u64,
    pub source_sequence:u64,
    pub original_source_sequence:u64,
    pub witnessed_sequence:u64,
    pub successor_id:String,
    pub successor_key_sha256:String,
    pub successor_epoch:u64,
    pub predecessor_signed_highwater_sha256:String,
    pub signer_id:String,
    pub signer_control_root:String,
    pub checkpoint_challenge:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedHighwater{pub record:Highwater,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy{
    pub expected_ledger_id:String,
    pub expected_signer_id:String,
    pub expected_control_root:String,
    pub originating_control_root:String,
    pub pinned_signing_key:PublicJwk,
    pub pinned_key_sha256:String,
    pub pinned_highwater_sha256:String,
    pub pinned_predecessor_sha256:String,
    pub expected_checkpoint_challenge:String,
    pub consumed_checkpoint_challenges:Vec<String>,
    pub retained_minimum_ordinal:u64,
    pub retained_minimum_source_ordinal:u64,
    pub retained_minimum_source_sequence:u64,
    pub retained_minimum_original_source_sequence:u64,
    pub retained_minimum_witnessed_sequence:u64,
    pub retained_ordinal:u64,
    pub retained_tip_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub observed_ordinal:Option<u64>,
    pub checkpoint_ordinal:u64,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
pub fn highwater_hash(h:&Highwater)->Result<String,serde_json::Error>{
    serde_json::to_vec(h).map(|b|sha256_hex(&b))
}
fn receipt_at(path:&Path,ordinal:u64)->Option<Receipt>{
    let i=usize::try_from(ordinal).ok()?.checked_sub(1)?;
    let raw=fs::read(path).ok()?;
    if raw.len() as u64>successor_custodian_consumption_617::MAX_JOURNAL_BYTES{return None;}
    raw.split(|b|*b==b'\n').nth(i).and_then(|line|serde_json::from_slice(line).ok())
}
pub fn assess(journal:&Path,signed:&SignedHighwater,policy:&Policy)->Verdict{
    let h=&signed.record;
    let mut reasons=Vec::new();
    if h.schema!=SCHEMA||h.ledger_id.is_empty()||
       h.ledger_id!=policy.expected_ledger_id{
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if h.ordinal==0||h.source_ordinal==0||h.source_sequence==0||
       h.original_source_sequence==0||h.witnessed_sequence==0||
       h.successor_epoch==0||h.successor_id.is_empty()||
       h.predecessor_custodian_id.is_empty()||h.consumption_challenge.is_empty()||
       !valid_sha(&h.receipt_sha256)||
       !valid_sha(&h.enrollment_record_sha256)||
       !valid_sha(&h.signed_enrollment_bytes_sha256)||
       !valid_sha(&h.checkpoint_bytes_sha256)||
       !valid_sha(&h.predecessor_highwater_sha256)||
       !valid_sha(&h.predecessor_enrollment_sha256)||
       !valid_sha(&h.predecessor_custodian_key_sha256)||
       !valid_sha(&h.historical_receipt_sha256)||
       !valid_sha(&h.successor_key_sha256){
        reasons.push("HIGHWATER_RECORD_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_sha256)||
       h.predecessor_signed_highwater_sha256!=policy.pinned_predecessor_sha256{
        reasons.push("HIGHWATER_PREDECESSOR_MISMATCH".into());
    }
    if h.signer_id.is_empty()||h.signer_id!=policy.expected_signer_id||
       h.signer_control_root.is_empty()||
       h.signer_control_root!=policy.expected_control_root||
       h.signer_control_root==policy.originating_control_root{
        reasons.push("SIGNER_IDENTITY_OR_CONTROL_COLLISION".into());
    }
    if h.checkpoint_challenge.is_empty()||
       h.checkpoint_challenge!=policy.expected_checkpoint_challenge||
       h.checkpoint_challenge==h.consumption_challenge||
       policy.consumed_checkpoint_challenges.contains(&h.checkpoint_challenge){
        reasons.push("CHECKPOINT_CHALLENGE_REPLAY".into());
    }
    if !valid_sha(&policy.pinned_highwater_sha256)||
       highwater_hash(h).ok().as_deref()!=Some(policy.pinned_highwater_sha256.as_str()){
        reasons.push("HIGHWATER_DOCUMENT_PIN_MISMATCH".into());
    }
    let key_sha=serde_json::to_vec(&policy.pinned_signing_key).ok().map(|b|sha256_hex(&b));
    if !valid_sha(&policy.pinned_key_sha256)||
       key_sha.as_deref()!=Some(policy.pinned_key_sha256.as_str()){
        reasons.push("HIGHWATER_SIGNING_KEY_PIN_MISMATCH".into());
    }
    let sig=hex::decode(&signed.signature_hex).ok()
        .and_then(|b|Signature::from_slice(&b).ok());
    match (verifying_key(&policy.pinned_signing_key),serde_json::to_vec(h),sig){
        (Ok(key),Ok(bytes),Some(sig)) if key.verify(&bytes,&sig).is_ok()=>{},
        _=>reasons.push("HIGHWATER_SIGNATURE_INVALID".into()),
    }
    let state=successor_custodian_consumption_617::inspect(journal);
    let observed_ordinal=match &state{
        Ok(s)=>Some(s.ordinal),
        Err(e)=>{reasons.push(format!("HISTORY_617_INVALID:{e}"));None},
    };
    if let Ok(s)=state{
        if s.ordinal<policy.retained_minimum_ordinal||
           s.source_ordinal<policy.retained_minimum_source_ordinal||
           s.source_sequence<policy.retained_minimum_source_sequence||
           s.original_source_sequence<policy.retained_minimum_original_source_sequence||
           s.witnessed_sequence<policy.retained_minimum_witnessed_sequence||
           h.ordinal<policy.retained_minimum_ordinal||
           h.source_ordinal<policy.retained_minimum_source_ordinal||
           h.source_sequence<policy.retained_minimum_source_sequence||
           h.original_source_sequence<policy.retained_minimum_original_source_sequence||
           h.witnessed_sequence<policy.retained_minimum_witnessed_sequence{
            reasons.push("HISTORICAL_HIGHWATER_ROLLBACK".into());
        }
        if policy.retained_ordinal==0||s.ordinal<policy.retained_ordinal||
           !valid_sha(&policy.retained_tip_sha256){
            reasons.push("RETAINED_JOURNAL_TIP_INVALID".into());
        }
        if receipt_at(journal,policy.retained_ordinal)
            .as_ref().map(|r|r.receipt_sha256.as_str())
            !=Some(policy.retained_tip_sha256.as_str()){
            reasons.push("RETAINED_HISTORICAL_PREFIX_CONFLICT".into());
        }
        if h.ordinal>s.ordinal{
            reasons.push("CHECKPOINT_ORDINAL_AHEAD_OF_HISTORY".into());
        }else if let Some(r)=receipt_at(journal,h.ordinal){
            if r.receipt_sha256!=h.receipt_sha256||
               r.consumption_challenge!=h.consumption_challenge||
               r.enrollment_record_sha256!=h.enrollment_record_sha256||
               r.signed_enrollment_bytes_sha256!=h.signed_enrollment_bytes_sha256||
               r.checkpoint_bytes_sha256!=h.checkpoint_bytes_sha256||
               r.predecessor_highwater_sha256!=h.predecessor_highwater_sha256||
               r.predecessor_enrollment_sha256!=h.predecessor_enrollment_sha256||
               r.predecessor_custodian_id!=h.predecessor_custodian_id||
               r.predecessor_custodian_key_sha256!=h.predecessor_custodian_key_sha256||
               r.historical_receipt_sha256!=h.historical_receipt_sha256||
               r.source_ordinal!=h.source_ordinal||
               r.source_sequence!=h.source_sequence||
               r.original_source_sequence!=h.original_source_sequence||
               r.witnessed_sequence!=h.witnessed_sequence||
               r.successor_id!=h.successor_id||
               r.successor_key_sha256!=h.successor_key_sha256||
               r.successor_epoch!=h.successor_epoch{
                reasons.push("HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE".into());
            }
        }else{
            reasons.push("HISTORICAL_RECEIPT_UNAVAILABLE".into());
        }
        if h.ordinal==policy.retained_ordinal&&
           h.receipt_sha256!=policy.retained_tip_sha256{
            reasons.push("RETAINED_CHECKPOINT_TIP_MISMATCH".into());
        }
        if s.ordinal==policy.retained_ordinal&&h.ordinal!=s.ordinal{
            reasons.push("CHECKPOINT_NOT_AT_RETAINED_TIP".into());
        }
    }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        observed_ordinal,checkpoint_ordinal:h.ordinal,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
