//! AETHER-607: two exact acquisitions of AETHER-606 signed highwater and
//! separately signed custodian enrollment. Documentary only: independent
//! historical custody, temporal precedence and external control remain HOLD.
use crate::{enrollment_highwater_606::{self,Policy as HighwaterPolicy,SignedHighwater},
    sha256_hex,verifying_key,PublicJwk};
use p256::ecdsa::{signature::Verifier,Signature};
use serde::{Deserialize,Serialize};
use std::{fs,path::Path};

pub const SCHEMA:&str="AETHER-607/frozen-consumption-highwater-custodian-enrollment-v1";
pub const MAX_BYTES:usize=1_048_576;
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Enrollment {
    pub schema:String,
    pub custodian_id:String,
    pub custodian_control_root:String,
    pub custodian_key_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub predecessor_checkpoint_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub enrollment_challenge:String,
    pub epoch:u64,
    pub sequence:u64,
    pub witnessed_sequence:u64,
    pub historical_receipt_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedEnrollment {
    pub record:Enrollment,
    pub signature_hex:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy {
    pub authority_key:PublicJwk,
    pub pinned_authority_key_sha256:String,
    pub pinned_enrollment_sha256:String,
    pub pinned_predecessor_enrollment_sha256:String,
    pub pinned_checkpoint_bytes_sha256:String,
    pub expected_custodian_id:String,
    pub expected_custodian_control_root:String,
    pub expected_enrollment_challenge:String,
    pub consumed_enrollment_challenges:Vec<String>,
    pub expected_epoch:u64,
    pub retained_minimum_sequence:u64,
    pub retained_minimum_witnessed_sequence:u64,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub observed_checkpoint_bytes_sha256:Option<String>,
    pub witnessed_sequence:Option<u64>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
pub fn enrollment_hash(record:&Enrollment)->Result<String,serde_json::Error>{
    serde_json::to_vec(record).map(|bytes|sha256_hex(&bytes))
}
fn acquire(path:&Path)->Option<Vec<u8>>{
    fs::read(path).ok().filter(|b|!b.is_empty()&&b.len()<=MAX_BYTES)
}
/// The caller-supplied pins must have been retained outside this acquisition.
/// Two equal local files do NOT establish separate custodians or timestamps.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal_605:&Path,
    highwater_a:&Path,highwater_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,policy:&Policy,
)->Verdict {
    let mut reasons=Vec::new();
    let ha=acquire(highwater_a);let hb=acquire(highwater_b);
    let ea=acquire(enrollment_a);let eb=acquire(enrollment_b);
    if ha.is_none()||hb.is_none()||ha!=hb{
        reasons.push("HIGHWATER_ACQUISITION_MISSING_OR_DIVERGENT".into());
    }
    if ea.is_none()||eb.is_none()||ea!=eb{
        reasons.push("ENROLLMENT_ACQUISITION_MISSING_OR_DIVERGENT".into());
    }
    let acquired_sha=ha.as_deref().map(sha256_hex);
    if !valid_sha(&policy.pinned_checkpoint_bytes_sha256)||
        acquired_sha.as_deref()!=Some(policy.pinned_checkpoint_bytes_sha256.as_str()){
        reasons.push("HIGHWATER_EXACT_BYTES_PIN_MISMATCH".into());
    }
    let highwater:Option<SignedHighwater>=ha.as_deref()
        .and_then(|b|serde_json::from_slice(b).ok());
    let witnessed_sequence=highwater.as_ref().map(|h|h.record.witnessed_sequence);
    if let Some(signed)=highwater.as_ref(){
        let v=enrollment_highwater_606::assess(journal_605,signed,highwater_policy);
        reasons.extend(v.reasons.into_iter().map(|r|format!("HIGHWATER_606:{r}")));
        if signed.record.sequence<policy.retained_minimum_sequence||
           signed.record.witnessed_sequence<policy.retained_minimum_witnessed_sequence{
            reasons.push("HIGHWATER_ROLLBACK_BELOW_RETAINED_FLOOR".into());
        }
    }else{
        reasons.push("SIGNED_HIGHWATER_MISSING_OR_INVALID".into());
    }
    let enrollment:Option<SignedEnrollment>=ea.as_deref()
        .and_then(|b|serde_json::from_slice(b).ok());
    if let Some(signed)=enrollment.as_ref(){
        let e=&signed.record;
        if e.schema!=SCHEMA||e.custodian_id.is_empty()||
           e.custodian_id!=policy.expected_custodian_id||
           e.custodian_control_root.is_empty()||
           e.custodian_control_root!=policy.expected_custodian_control_root||
           e.custodian_control_root==highwater_policy.expected_control_root||
           e.custodian_control_root==highwater_policy.originating_control_root{
            reasons.push("CUSTODIAN_IDENTITY_OR_CONTROL_COLLISION".into());
        }
        let authority_key_hash=serde_json::to_vec(&policy.authority_key)
            .ok().map(|b|sha256_hex(&b));
        if !valid_sha(&policy.pinned_authority_key_sha256)||
           authority_key_hash.as_deref()!=Some(policy.pinned_authority_key_sha256.as_str())||
           authority_key_hash.as_deref()==Some(highwater_policy.pinned_key_sha256.as_str()){
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION".into());
        }
        if !valid_sha(&e.custodian_key_sha256)||
           e.custodian_key_sha256!=policy.pinned_authority_key_sha256{
            reasons.push("ENROLLED_CUSTODIAN_KEY_MISMATCH".into());
        }
        if !valid_sha(&e.checkpoint_bytes_sha256)||
           acquired_sha.as_deref()!=Some(e.checkpoint_bytes_sha256.as_str()){
            reasons.push("ENROLLMENT_CHECKPOINT_BYTES_MISMATCH".into());
        }
        if !valid_sha(&e.predecessor_checkpoint_sha256)||
           e.predecessor_checkpoint_sha256!=highwater_policy.pinned_predecessor_sha256||
           !valid_sha(&e.predecessor_enrollment_sha256)||
           !valid_sha(&policy.pinned_predecessor_enrollment_sha256)||
           e.predecessor_enrollment_sha256!=policy.pinned_predecessor_enrollment_sha256{
            reasons.push("ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH".into());
        }
        if e.epoch==0||e.epoch!=policy.expected_epoch||
           e.enrollment_challenge.is_empty()||
           e.enrollment_challenge!=policy.expected_enrollment_challenge||
           e.enrollment_challenge==highwater_policy.expected_checkpoint_challenge||
           policy.consumed_enrollment_challenges.contains(&e.enrollment_challenge){
            reasons.push("ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH".into());
        }
        if !valid_sha(&e.historical_receipt_sha256)||
           highwater.as_ref().is_none_or(|h|
             e.sequence!=h.record.sequence||
             e.witnessed_sequence!=h.record.witnessed_sequence||
             e.historical_receipt_sha256!=h.record.receipt_sha256){
            reasons.push("ENROLLMENT_HISTORICAL_RECEIPT_MISMATCH".into());
        }
        if e.sequence<policy.retained_minimum_sequence||
           e.witnessed_sequence<policy.retained_minimum_witnessed_sequence{
            reasons.push("ENROLLMENT_ROLLBACK_BELOW_RETAINED_FLOOR".into());
        }
        if !valid_sha(&policy.pinned_enrollment_sha256)||
           enrollment_hash(e).ok().as_deref()!=Some(policy.pinned_enrollment_sha256.as_str()){
            reasons.push("ENROLLMENT_RECORD_PIN_MISMATCH".into());
        }
        let sig=hex::decode(&signed.signature_hex).ok()
            .and_then(|b|Signature::from_slice(&b).ok());
        match (verifying_key(&policy.authority_key),serde_json::to_vec(e),sig){
            (Ok(key),Ok(b),Some(s)) if key.verify(&b,&s).is_ok()=>{},
            _=>reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()),
        }
    }else{
        reasons.push("SIGNED_ENROLLMENT_MISSING_OR_INVALID".into());
    }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        observed_checkpoint_bytes_sha256:acquired_sha,witnessed_sequence,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
