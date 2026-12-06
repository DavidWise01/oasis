//! AETHER-592: byte-exact paired readback of AETHER-591 checkpoint and signed
//! custodian enrollment. This is documentary validation only: source provenance,
//! separate administration and historically prior retention remain unproven.
use crate::{runner_highwater_591::{self, Policy as HighwaterPolicy, SignedHighwater},
    sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA:&str="AETHER-592/frozen-custodian-enrollment-v1";
const LIMIT:usize=1_048_576;
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Enrollment {
    pub schema:String,
    pub custodian_id:String,
    pub custodian_control_root:String,
    pub custodian_key_sha256:String,
    pub frozen_highwater_bytes_sha256:String,
    pub previous_enrollment_sha256:String,
    pub epoch:u64,
    pub enrollment_nonce:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedEnrollment {pub record:Enrollment,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy {
    pub authority_key:PublicJwk,
    pub pinned_authority_key_sha256:String,
    pub pinned_enrollment_sha256:String,
    pub pinned_previous_enrollment_sha256:String,
    pub expected_epoch:u64,
    pub expected_nonce:String,
    pub consumed_nonces:Vec<String>,
    pub pinned_highwater_bytes_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub frozen_highwater_sha256:Option<String>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{
    s.len()==64 && s.bytes().all(|b|b.is_ascii_hexdigit()) && s==s.to_ascii_lowercase()
}
pub fn enrollment_hash(e:&Enrollment)->Result<String,serde_json::Error>{
    serde_json::to_vec(e).map(|v|sha256_hex(&v))
}
fn file(path:&Path)->Option<Vec<u8>>{
    fs::read(path).ok().filter(|v|!v.is_empty()&&v.len()<=LIMIT)
}
/// Two distinct materialized file pairs are compared byte-for-byte; this cannot
/// prove they came from two different remote systems or prior historical eras.
pub fn assess(
    journal:&Path,
    highwater_a:&Path,
    highwater_b:&Path,
    enrollment_a:&Path,
    enrollment_b:&Path,
    checkpoint_policy:&HighwaterPolicy,
    enrollment_policy:&Policy,
)->Verdict{
    let mut reasons=Vec::new();
    let a=file(highwater_a);
    let b=file(highwater_b);
    let ea=file(enrollment_a);
    let eb=file(enrollment_b);
    if a.is_none()||b.is_none()||a!=b{
        reasons.push("FROZEN_HIGHWATER_READBACK_MISSING_OR_DIVERGENT".into());
    }
    if ea.is_none()||eb.is_none()||ea!=eb{
        reasons.push("FROZEN_ENROLLMENT_READBACK_MISSING_OR_DIVERGENT".into());
    }
    let digest=a.as_deref().map(sha256_hex);
    if !valid_sha(&enrollment_policy.pinned_highwater_bytes_sha256)||
        digest.as_deref()!=Some(enrollment_policy.pinned_highwater_bytes_sha256.as_str()){
        reasons.push("FROZEN_HIGHWATER_BYTE_PIN_MISMATCH".into());
    }
    let signed:Option<SignedHighwater>=a.as_deref().and_then(|v|serde_json::from_slice(v).ok());
    if let Some(s)=signed.as_ref(){
        let v=runner_highwater_591::assess(journal,s,checkpoint_policy);
        for r in v.reasons { reasons.push(format!("HIGHWATER_591:{r}")); }
    }else{reasons.push("FROZEN_SIGNED_HIGHWATER_INVALID".into());}
    let enrollment:Option<SignedEnrollment>=ea.as_deref()
        .and_then(|v|serde_json::from_slice(v).ok());
    if let Some(s)=enrollment.as_ref(){
        let e=&s.record;
        if e.schema!=SCHEMA||e.custodian_id!=checkpoint_policy.expected_custodian_id||
            e.custodian_control_root!=checkpoint_policy.expected_custodian_control_root||
            e.custodian_id.is_empty()||e.custodian_control_root.is_empty(){
            reasons.push("ENROLLED_CUSTODIAN_IDENTITY_MISMATCH".into());
        }
        let key_hash=serde_json::to_vec(&checkpoint_policy.pinned_custodian_key)
            .ok().map(|v|sha256_hex(&v));
        if !valid_sha(&e.custodian_key_sha256)||
            key_hash.as_deref()!=Some(e.custodian_key_sha256.as_str())||
            e.custodian_key_sha256!=checkpoint_policy.pinned_custodian_key_sha256{
            reasons.push("ENROLLED_CUSTODIAN_KEY_MISMATCH".into());
        }
        if !valid_sha(&e.frozen_highwater_bytes_sha256)||
            digest.as_deref()!=Some(e.frozen_highwater_bytes_sha256.as_str()){
            reasons.push("ENROLLED_HIGHWATER_BYTE_BINDING_MISMATCH".into());
        }
        if !valid_sha(&enrollment_policy.pinned_previous_enrollment_sha256)||
            e.previous_enrollment_sha256!=enrollment_policy.pinned_previous_enrollment_sha256{
            reasons.push("FROZEN_ENROLLMENT_PREDECESSOR_MISMATCH".into());
        }
        if e.epoch==0||e.epoch!=enrollment_policy.expected_epoch||
            e.enrollment_nonce.is_empty()||
            e.enrollment_nonce!=enrollment_policy.expected_nonce||
            enrollment_policy.consumed_nonces.contains(&e.enrollment_nonce)||
            e.enrollment_nonce==checkpoint_policy.expected_checkpoint_nonce{
            reasons.push("ENROLLMENT_EPOCH_OR_NONCE_REPLAY".into());
        }
        if !valid_sha(&enrollment_policy.pinned_enrollment_sha256)||
            enrollment_hash(e).ok().as_deref()!=Some(enrollment_policy.pinned_enrollment_sha256.as_str()){
            reasons.push("FROZEN_ENROLLMENT_DOCUMENT_PIN_MISMATCH".into());
        }
        let authority_hash=serde_json::to_vec(&enrollment_policy.authority_key)
            .ok().map(|v|sha256_hex(&v));
        if !valid_sha(&enrollment_policy.pinned_authority_key_sha256)||
            authority_hash.as_deref()!=Some(enrollment_policy.pinned_authority_key_sha256.as_str())||
            authority_hash==key_hash{
            reasons.push("ENROLLMENT_AUTHORITY_KEY_PIN_OR_SEPARATION_FAILED".into());
        }
        let sig=hex::decode(&s.signature_hex).ok()
            .and_then(|v|Signature::from_slice(&v).ok());
        match (verifying_key(&enrollment_policy.authority_key),serde_json::to_vec(e),sig){
            (Ok(k),Ok(v),Some(sig)) if k.verify(&v,&sig).is_ok()=>{},
            _=>reasons.push("ENROLLMENT_SIGNATURE_INVALID".into()),
        }
    }else{reasons.push("FROZEN_SIGNED_ENROLLMENT_INVALID".into());}
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        frozen_highwater_sha256:digest,independent_historical_custody:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false}
}
