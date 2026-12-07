//! AETHER-622: two byte-identical AETHER-621 checkpoint acquisitions and
//! separately P-256 signed successor enrollment, original 620 readback.
//! Documentary only: distinct names/keys cannot prove independent custody.
use crate::{
    custodian_highwater_621::{self,Policy as HighwaterPolicy,SignedHighwater},
    sha256_hex,verifying_key,PublicJwk,
};
use p256::ecdsa::{signature::Verifier,Signature};
use serde::{Deserialize,Serialize};
use std::{fs,path::Path};
pub const SCHEMA:&str="AETHER-622/frozen-custodian-highwater-successor-enrollment-v1";
pub const MAX_BYTES:usize=1_048_576;

#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Enrollment{
    pub schema:String,
    pub successor_id:String,
    pub successor_control_root:String,
    pub successor_key_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub predecessor_highwater_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub predecessor_custodian_id:String,
    pub predecessor_custodian_key_sha256:String,
    pub historical_receipt_sha256:String,
    pub ordinal:u64,
    pub source_ordinal:u64,
    pub source_sequence:u64,
    pub original_source_sequence:u64,
    pub witnessed_sequence:u64,
    pub epoch:u64,
    pub challenge_nonce:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedEnrollment{pub record:Enrollment,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy{
    pub authority_key:PublicJwk,
    pub pinned_authority_key_sha256:String,
    pub successor_key:PublicJwk,
    pub pinned_successor_key_sha256:String,
    pub pinned_enrollment_sha256:String,
    pub pinned_predecessor_enrollment_sha256:String,
    pub pinned_checkpoint_bytes_sha256:String,
    pub expected_successor_id:String,
    pub expected_control_root:String,
    pub expected_challenge_nonce:String,
    pub consumed_challenge_nonces:Vec<String>,
    pub expected_epoch:u64,
    pub retained_minimum_ordinal:u64,
    pub retained_minimum_source_ordinal:u64,
    pub retained_minimum_source_sequence:u64,
    pub retained_minimum_original_source_sequence:u64,
    pub retained_minimum_witnessed_sequence:u64,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub acquired_checkpoint_sha256:Option<String>,
    pub ordinal:Option<u64>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
pub fn enrollment_hash(e:&Enrollment)->Result<String,serde_json::Error>{
    serde_json::to_vec(e).map(|v|sha256_hex(&v))
}
fn read(path:&Path)->Option<Vec<u8>>{
    fs::read(path).ok().filter(|v|!v.is_empty()&&v.len()<=MAX_BYTES)
}
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal_620:&Path,checkpoint_a:&Path,checkpoint_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,policy:&Policy,
)->Verdict{
    let mut reasons=Vec::new();
    let ca=read(checkpoint_a);let cb=read(checkpoint_b);
    let ea=read(enrollment_a);let eb=read(enrollment_b);
    if ca.is_none()||cb.is_none()||ca!=cb{
        reasons.push("CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT".into());
    }
    if ea.is_none()||eb.is_none()||ea!=eb{
        reasons.push("ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT".into());
    }
    let acquired_sha=ca.as_deref().map(sha256_hex);
    if !valid_sha(&policy.pinned_checkpoint_bytes_sha256)||
       acquired_sha.as_deref()!=Some(policy.pinned_checkpoint_bytes_sha256.as_str()){
        reasons.push("CHECKPOINT_EXACT_BYTES_PIN_MISMATCH".into());
    }
    let checkpoint:Option<SignedHighwater>=ca.as_deref()
        .and_then(|v|serde_json::from_slice(v).ok());
    if let Some(h)=checkpoint.as_ref(){
        let v=custodian_highwater_621::assess(journal_620,h,highwater_policy);
        reasons.extend(v.reasons.into_iter().map(|r|format!("HIGHWATER_621:{r}")));
        if h.record.ordinal<policy.retained_minimum_ordinal||
           h.record.source_ordinal<policy.retained_minimum_source_ordinal||
           h.record.source_sequence<policy.retained_minimum_source_sequence||
           h.record.original_source_sequence<policy.retained_minimum_original_source_sequence||
           h.record.witnessed_sequence<policy.retained_minimum_witnessed_sequence{
            reasons.push("CHECKPOINT_ROLLBACK_BELOW_RETAINED_FLOOR".into());
        }
    }else{
        reasons.push("SIGNED_CHECKPOINT_MISSING_OR_INVALID".into());
    }
    let enrollment:Option<SignedEnrollment>=ea.as_deref()
        .and_then(|v|serde_json::from_slice(v).ok());
    if let Some(signed)=enrollment.as_ref(){
        let e=&signed.record;
        if e.schema!=SCHEMA||e.successor_id.is_empty()||
           e.successor_id!=policy.expected_successor_id||
           e.successor_id==highwater_policy.expected_signer_id||
           e.successor_control_root.is_empty()||
           e.successor_control_root!=policy.expected_control_root||
           e.successor_control_root==highwater_policy.expected_control_root||
           e.successor_control_root==highwater_policy.originating_control_root{
            reasons.push("SUCCESSOR_IDENTITY_OR_CONTROL_COLLISION".into());
        }
        let authority_sha=serde_json::to_vec(&policy.authority_key)
            .ok().map(|v|sha256_hex(&v));
        let successor_sha=serde_json::to_vec(&policy.successor_key)
            .ok().map(|v|sha256_hex(&v));
        if !valid_sha(&policy.pinned_authority_key_sha256)||
           authority_sha.as_deref()!=Some(policy.pinned_authority_key_sha256.as_str())||
           authority_sha==successor_sha||
           authority_sha.as_deref()==Some(highwater_policy.pinned_key_sha256.as_str()){
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION".into());
        }
        if !valid_sha(&policy.pinned_successor_key_sha256)||
           successor_sha.as_deref()!=Some(policy.pinned_successor_key_sha256.as_str())||
           e.successor_key_sha256!=policy.pinned_successor_key_sha256||
           successor_sha.as_deref()==Some(highwater_policy.pinned_key_sha256.as_str()){
            reasons.push("SUCCESSOR_KEY_SUBSTITUTION_OR_COLLISION".into());
        }
        if !valid_sha(&e.checkpoint_bytes_sha256)||
           acquired_sha.as_deref()!=Some(e.checkpoint_bytes_sha256.as_str()){
            reasons.push("ENROLLMENT_CHECKPOINT_BYTES_MISMATCH".into());
        }
        if !valid_sha(&e.predecessor_highwater_sha256)||
           e.predecessor_highwater_sha256!=highwater_policy.pinned_predecessor_sha256||
           !valid_sha(&e.predecessor_enrollment_sha256)||
           !valid_sha(&policy.pinned_predecessor_enrollment_sha256)||
           e.predecessor_enrollment_sha256!=policy.pinned_predecessor_enrollment_sha256{
            reasons.push("ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH".into());
        }
        if checkpoint.as_ref().is_none_or(|h|
           e.ordinal!=h.record.ordinal||
           e.source_ordinal!=h.record.source_ordinal||
           e.source_sequence!=h.record.source_sequence||
           e.original_source_sequence!=h.record.original_source_sequence||
           e.witnessed_sequence!=h.record.witnessed_sequence||
           e.historical_receipt_sha256!=h.record.receipt_sha256||
           e.predecessor_custodian_id!=h.record.custodian_id||
           e.predecessor_custodian_key_sha256!=h.record.custodian_key_sha256){
            reasons.push("ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH".into());
        }
        if e.ordinal<policy.retained_minimum_ordinal||
           e.source_ordinal<policy.retained_minimum_source_ordinal||
           e.source_sequence<policy.retained_minimum_source_sequence||
           e.original_source_sequence<policy.retained_minimum_original_source_sequence||
           e.witnessed_sequence<policy.retained_minimum_witnessed_sequence{
            reasons.push("ENROLLMENT_ROLLBACK_BELOW_RETAINED_FLOOR".into());
        }
        if e.epoch==0||e.epoch!=policy.expected_epoch||
           e.challenge_nonce.is_empty()||
           e.challenge_nonce!=policy.expected_challenge_nonce||
           e.challenge_nonce==highwater_policy.expected_checkpoint_challenge||
           policy.consumed_challenge_nonces.contains(&e.challenge_nonce){
            reasons.push("ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH".into());
        }
        if !valid_sha(&policy.pinned_enrollment_sha256)||
           enrollment_hash(e).ok().as_deref()!=Some(policy.pinned_enrollment_sha256.as_str()){
            reasons.push("ENROLLMENT_RECORD_PIN_MISMATCH".into());
        }
        let sig=hex::decode(&signed.signature_hex).ok()
            .and_then(|bytes|Signature::from_slice(&bytes).ok());
        match (verifying_key(&policy.authority_key),serde_json::to_vec(e),sig){
            (Ok(k),Ok(bytes),Some(s)) if k.verify(&bytes,&s).is_ok()=>{},
            _=>reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()),
        }
    }else{
        reasons.push("SIGNED_ENROLLMENT_MISSING_OR_INVALID".into());
    }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        acquired_checkpoint_sha256:acquired_sha,
        ordinal:checkpoint.as_ref().map(|h|h.record.ordinal),
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
