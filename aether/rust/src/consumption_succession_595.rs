//! AETHER-595: two exact readbacks of AETHER-594 highwater and signed
//! custodian succession. Documentary parity is not proof of remote custody.
use crate::{consumption_highwater_594::{self, Policy as HighwaterPolicy, SignedHighwater},
    sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{fs,path::Path};

pub const SCHEMA:&str="AETHER-595/signed-custodian-succession-v1";
pub const MAX_BYTES:usize=1_048_576;
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Succession {
    pub schema:String,
    pub old_custodian_id:String,
    pub new_custodian_id:String,
    pub new_control_root:String,
    pub new_key_sha256:String,
    pub inherited_highwater_sha256:String,
    pub predecessor_succession_sha256:String,
    pub challenge_nonce:String,
    pub epoch:u64,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedSuccession {pub record:Succession,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy {
    pub successor_key:PublicJwk,
    pub pinned_successor_key_sha256:String,
    pub expected_new_custodian_id:String,
    pub expected_new_control_root:String,
    pub expected_challenge_nonce:String,
    pub used_challenges:Vec<String>,
    pub expected_epoch:u64,
    pub pinned_highwater_bytes_sha256:String,
    pub pinned_succession_sha256:String,
    pub pinned_predecessor_succession_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub highwater_sha256:Option<String>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
pub fn succession_hash(r:&Succession)->Result<String,serde_json::Error>{
    serde_json::to_vec(r).map(|v|sha256_hex(&v))
}
fn read(path:&Path)->Option<Vec<u8>>{
    fs::read(path).ok().filter(|b|!b.is_empty()&&b.len()<=MAX_BYTES)
}
/// Successor signs their claim to inherit the exact frozen checkpoint bytes.
/// The incoming authority, its key pin and provenance remain caller-controlled.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal:&Path,highwater_a:&Path,highwater_b:&Path,
    succession_a:&Path,succession_b:&Path,
    highwater_policy:&HighwaterPolicy,policy:&Policy,
)->Verdict{
    let mut reasons=Vec::new();
    let a=read(highwater_a);
    let b=read(highwater_b);
    let sa=read(succession_a);
    let sb=read(succession_b);
    if a.is_none()||b.is_none()||a!=b{
        reasons.push("HIGHWATER_READBACK_DIVERGENCE".into());
    }
    if sa.is_none()||sb.is_none()||sa!=sb{
        reasons.push("SUCCESSION_READBACK_DIVERGENCE".into());
    }
    let highwater_sha=a.as_deref().map(sha256_hex);
    if !valid_sha(&policy.pinned_highwater_bytes_sha256)||
        highwater_sha.as_deref()!=Some(policy.pinned_highwater_bytes_sha256.as_str()){
        reasons.push("HIGHWATER_BYTE_PIN_MISMATCH".into());
    }
    let signed_highwater:Option<SignedHighwater>=a.as_deref()
        .and_then(|v|serde_json::from_slice(v).ok());
    match signed_highwater.as_ref(){
        Some(h)=>{
            let check=consumption_highwater_594::assess(journal,h,highwater_policy);
            for reason in check.reasons{reasons.push(format!("HIGHWATER_594:{reason}"));}
        },
        None=>reasons.push("HIGHWATER_DOCUMENT_INVALID".into()),
    }
    let signed_succession:Option<SignedSuccession>=sa.as_deref()
        .and_then(|v|serde_json::from_slice(v).ok());
    if let Some(s)=signed_succession.as_ref(){
        let r=&s.record;
        if r.schema!=SCHEMA||r.old_custodian_id!=highwater_policy.expected_custodian_id||
            r.new_custodian_id.is_empty()||
            r.new_custodian_id==r.old_custodian_id||
            r.new_custodian_id!=policy.expected_new_custodian_id||
            r.new_control_root.is_empty()||
            r.new_control_root==highwater_policy.expected_custodian_control_root||
            r.new_control_root==highwater_policy.originating_control_root||
            r.new_control_root!=policy.expected_new_control_root{
            reasons.push("SUCCESSION_IDENTITY_OR_CONTROL_COLLISION".into());
        }
        let successor_key_hash=serde_json::to_vec(&policy.successor_key)
            .ok().map(|v|sha256_hex(&v));
        if !valid_sha(&policy.pinned_successor_key_sha256)||
            successor_key_hash.as_deref()!=Some(policy.pinned_successor_key_sha256.as_str())||
            r.new_key_sha256!=policy.pinned_successor_key_sha256||
            policy.pinned_successor_key_sha256==highwater_policy.pinned_custodian_key_sha256{
            reasons.push("SUCCESSOR_KEY_PIN_OR_COLLISION".into());
        }
        if !valid_sha(&r.inherited_highwater_sha256)||
            highwater_sha.as_deref()!=Some(r.inherited_highwater_sha256.as_str()){
            reasons.push("SUCCESSION_HIGHWATER_BINDING_DIVERGENCE".into());
        }
        if !valid_sha(&policy.pinned_predecessor_succession_sha256)||
            r.predecessor_succession_sha256!=policy.pinned_predecessor_succession_sha256{
            reasons.push("SUCCESSION_PREDECESSOR_MISMATCH".into());
        }
        if r.epoch==0||r.epoch!=policy.expected_epoch||
            r.challenge_nonce.is_empty()||r.challenge_nonce!=policy.expected_challenge_nonce||
            r.challenge_nonce==highwater_policy.expected_witness_nonce||
            policy.used_challenges.contains(&r.challenge_nonce){
            reasons.push("SUCCESSION_CHALLENGE_REPLAY_OR_EPOCH".into());
        }
        if !valid_sha(&policy.pinned_succession_sha256)||
            succession_hash(r).ok().as_deref()!=Some(policy.pinned_succession_sha256.as_str()){
            reasons.push("SUCCESSION_DOCUMENT_PIN_MISMATCH".into());
        }
        let signature=hex::decode(&s.signature_hex).ok()
            .and_then(|bytes|Signature::from_slice(&bytes).ok());
        match (verifying_key(&policy.successor_key),serde_json::to_vec(r),signature){
            (Ok(key),Ok(bytes),Some(sig)) if key.verify(&bytes,&sig).is_ok()=>{},
            _=>reasons.push("SUCCESSION_SIGNATURE_INVALID".into()),
        }
    } else { reasons.push("SUCCESSION_DOCUMENT_INVALID".into()); }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        highwater_sha256:highwater_sha,independent_historical_custody:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false}
}
