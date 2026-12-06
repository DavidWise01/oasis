//! AETHER-604: two exact signed-highwater acquisitions and enrolled historical custody.
//! Documentary consistency is not evidence of independent historical retention.
use crate::{sha256_hex,verifying_key,PublicJwk,witness_highwater_603::{self,Policy as HighwaterPolicy,SignedHighwater}};
use p256::ecdsa::{signature::Verifier,Signature};
use serde::{Deserialize,Serialize};
use std::{fs,path::Path};

pub const SCHEMA:&str="AETHER-604/frozen-witness-highwater-enrollment-v1";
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
    pub challenge_nonce:String,
    pub epoch:u64,
    pub witnessed_sequence:u64,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedEnrollment {pub record:Enrollment,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy {
    pub authority_key:PublicJwk,
    pub pinned_authority_key_sha256:String,
    pub pinned_enrollment_sha256:String,
    pub pinned_predecessor_enrollment_sha256:String,
    pub pinned_checkpoint_bytes_sha256:String,
    pub expected_enrollment_nonce:String,
    pub consumed_enrollment_nonces:Vec<String>,
    pub expected_epoch:u64,
    pub previously_witnessed_sequence:u64,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub acquired_checkpoint_sha256:Option<String>,
    pub witnessed_sequence:Option<u64>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()}
pub fn enrollment_hash(e:&Enrollment)->Result<String,serde_json::Error>{
    serde_json::to_vec(e).map(|b|sha256_hex(&b))
}
fn read(path:&Path)->Option<Vec<u8>>{
    fs::read(path).ok().filter(|v|!v.is_empty()&&v.len()<=MAX_BYTES)
}
/// All pins must be supplied from outside the files being assessed.
/// Neither two paths nor distinct claimed control roots establish custody independence.
pub fn assess(
    journal_602:&Path,checkpoint_a:&Path,checkpoint_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,policy:&Policy,
)->Verdict {
    let mut reasons=Vec::new();
    let a=read(checkpoint_a);let b=read(checkpoint_b);
    let ea=read(enrollment_a);let eb=read(enrollment_b);
    if a.is_none()||b.is_none()||a!=b{
        reasons.push("CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT".into());
    }
    if ea.is_none()||eb.is_none()||ea!=eb{
        reasons.push("ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT".into());
    }
    let digest=a.as_deref().map(sha256_hex);
    if !valid_sha(&policy.pinned_checkpoint_bytes_sha256)||
       digest.as_deref()!=Some(policy.pinned_checkpoint_bytes_sha256.as_str()){
        reasons.push("CHECKPOINT_EXACT_BYTES_PIN_MISMATCH".into());
    }
    let checkpoint:Option<SignedHighwater>=a.as_deref()
        .and_then(|raw|serde_json::from_slice(raw).ok());
    let witnessed_sequence=checkpoint.as_ref().map(|h|h.record.sequence);
    if let Some(h)=checkpoint.as_ref(){
        let v=witness_highwater_603::assess(journal_602,h,highwater_policy);
        reasons.extend(v.reasons.into_iter().map(|r|format!("HIGHWATER_603:{r}")));
        if h.record.sequence<policy.previously_witnessed_sequence{
            reasons.push("CHECKPOINT_ROLLBACK_BELOW_RETAINED_HIGHWATER".into());
        }
    }else{
        reasons.push("SIGNED_CHECKPOINT_MISSING_OR_INVALID".into());
    }
    let enrollment:Option<SignedEnrollment>=ea.as_deref()
        .and_then(|raw|serde_json::from_slice(raw).ok());
    if let Some(signed)=enrollment.as_ref(){
        let e=&signed.record;
        if e.schema!=SCHEMA||e.custodian_id.is_empty()||
           e.custodian_id!=highwater_policy.expected_custodian_id||
           e.custodian_control_root.is_empty()||
           e.custodian_control_root!=highwater_policy.expected_control_root||
           e.custodian_control_root==highwater_policy.originating_control_root {
            reasons.push("ENROLLMENT_CUSTODIAN_IDENTITY_MISMATCH".into());
        }
        let custodian_sha=serde_json::to_vec(&highwater_policy.pinned_key)
            .ok().map(|b|sha256_hex(&b));
        if !valid_sha(&e.custodian_key_sha256)||
           custodian_sha.as_deref()!=Some(e.custodian_key_sha256.as_str())||
           e.custodian_key_sha256!=highwater_policy.pinned_key_sha256{
            reasons.push("ENROLLMENT_CUSTODIAN_KEY_MISMATCH".into());
        }
        if !valid_sha(&e.checkpoint_bytes_sha256)||
           digest.as_deref()!=Some(e.checkpoint_bytes_sha256.as_str()){
            reasons.push("ENROLLMENT_CHECKPOINT_BYTES_MISMATCH".into());
        }
        if !valid_sha(&e.predecessor_checkpoint_sha256)||
           e.predecessor_checkpoint_sha256!=highwater_policy.pinned_predecessor_sha256||
           !valid_sha(&policy.pinned_predecessor_enrollment_sha256)||
           e.predecessor_enrollment_sha256!=policy.pinned_predecessor_enrollment_sha256{
            reasons.push("ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH".into());
        }
        if e.witnessed_sequence==0||Some(e.witnessed_sequence)!=witnessed_sequence||
           e.witnessed_sequence<policy.previously_witnessed_sequence{
            reasons.push("ENROLLMENT_SEQUENCE_OR_ROLLBACK_MISMATCH".into());
        }
        if e.epoch==0||e.epoch!=policy.expected_epoch||
           e.challenge_nonce.is_empty()||
           e.challenge_nonce!=policy.expected_enrollment_nonce||
           e.challenge_nonce==highwater_policy.expected_checkpoint_nonce||
           policy.consumed_enrollment_nonces.contains(&e.challenge_nonce){
            reasons.push("ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH".into());
        }
        if !valid_sha(&policy.pinned_enrollment_sha256)||
           enrollment_hash(e).ok().as_deref()!=Some(policy.pinned_enrollment_sha256.as_str()){
            reasons.push("ENROLLMENT_RECORD_PIN_MISMATCH".into());
        }
        let authority_sha=serde_json::to_vec(&policy.authority_key)
            .ok().map(|b|sha256_hex(&b));
        if !valid_sha(&policy.pinned_authority_key_sha256)||
           authority_sha.as_deref()!=Some(policy.pinned_authority_key_sha256.as_str())||
           authority_sha==custodian_sha{
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION".into());
        }
        let sig=hex::decode(&signed.signature_hex).ok()
            .and_then(|b|Signature::from_slice(&b).ok());
        match (verifying_key(&policy.authority_key),serde_json::to_vec(e),sig){
            (Ok(k),Ok(bytes),Some(s)) if k.verify(&bytes,&s).is_ok()=>{},
            _=>reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()),
        }
    }else{
        reasons.push("SIGNED_ENROLLMENT_MISSING_OR_INVALID".into());
    }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        acquired_checkpoint_sha256:digest,witnessed_sequence,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
