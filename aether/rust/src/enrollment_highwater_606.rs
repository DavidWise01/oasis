//! AETHER-606 signed consumption highwater over an exact AETHER-605 prefix.
//! Locally signed documentary evidence never proves historical independent custody.
use crate::{enrollment_consumption_605::{self,Receipt},sha256_hex,verifying_key,PublicJwk};
use p256::ecdsa::{signature::Verifier,Signature};
use serde::{Deserialize,Serialize};
use std::{fs,path::Path};

pub const SCHEMA:&str="AETHER-606/signed-enrollment-consumption-highwater-v1";
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Highwater {
    pub schema:String,
    pub ledger_id:String,
    pub sequence:u64,
    pub receipt_sha256:String,
    pub receipt_challenge_nonce:String,
    pub enrollment_record_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub witnessed_sequence:u64,
    pub custodian_id:String,
    pub custodian_epoch:u64,
    pub predecessor_highwater_sha256:String,
    pub signer_id:String,
    pub signer_control_root:String,
    pub checkpoint_challenge:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct SignedHighwater {pub record:Highwater,pub signature_hex:String}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Policy {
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
    pub retained_minimum_sequence:u64,
    pub retained_minimum_witnessed_sequence:u64,
    pub retained_sequence:u64,
    pub retained_tip_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub reasons:Vec<String>,
    pub observed_sequence:Option<u64>,
    pub checkpoint_sequence:u64,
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
pub fn assess(journal:&Path,signed:&SignedHighwater,policy:&Policy)->Verdict{
    let h=&signed.record;let mut reasons=Vec::new();
    if h.schema!=SCHEMA||h.ledger_id.is_empty()||h.ledger_id!=policy.expected_ledger_id{
        reasons.push("HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH".into());
    }
    if h.sequence==0||h.witnessed_sequence==0||h.custodian_epoch==0||
        h.receipt_challenge_nonce.is_empty()||h.custodian_id.is_empty()||
        !valid_sha(&h.receipt_sha256)||!valid_sha(&h.enrollment_record_sha256)||
        !valid_sha(&h.checkpoint_bytes_sha256){
        reasons.push("HIGHWATER_RECORD_INVALID".into());
    }
    if !valid_sha(&policy.pinned_predecessor_sha256)||
        h.predecessor_highwater_sha256!=policy.pinned_predecessor_sha256{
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
        h.checkpoint_challenge==h.receipt_challenge_nonce||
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
    let state=enrollment_consumption_605::inspect(journal);
    let observed_sequence=match &state{
        Ok(s)=>Some(s.sequence),
        Err(e)=>{reasons.push(format!("HISTORY_605_INVALID:{e}"));None},
    };
    if let Ok(s)=state{
        if s.sequence<policy.retained_minimum_sequence||
            s.witnessed_sequence<policy.retained_minimum_witnessed_sequence||
            h.sequence<policy.retained_minimum_sequence||
            h.witnessed_sequence<policy.retained_minimum_witnessed_sequence{
            reasons.push("HISTORICAL_HIGHWATER_ROLLBACK".into());
        }
        if s.sequence<policy.retained_sequence||
            !valid_sha(&policy.retained_tip_sha256)||
            s.sequence<1||
            (s.sequence==policy.retained_sequence&&s.tip_sha256!=policy.retained_tip_sha256){
            reasons.push("RETAINED_JOURNAL_TIP_CONFLICT".into());
        }
        // Compare the exact historical retained ordinal even after successors.
        if policy.retained_sequence==0{
            reasons.push("RETAINED_SEQUENCE_INVALID".into());
        }else{
            let historical=fs::read(journal).ok().and_then(|raw|
                usize::try_from(policy.retained_sequence).ok()
                    .and_then(|n|n.checked_sub(1))
                    .and_then(|i|raw.split(|b|*b==b'\n').nth(i)
                        .and_then(|line|serde_json::from_slice::<Receipt>(line).ok())));
            if historical.as_ref().map(|r|r.receipt_sha256.as_str())
                !=Some(policy.retained_tip_sha256.as_str()){
                reasons.push("RETAINED_HISTORICAL_PREFIX_CONFLICT".into());
            }
        }
        if h.sequence>s.sequence{
            reasons.push("CHECKPOINT_SEQUENCE_AHEAD_OF_HISTORY".into());
        }else if h.sequence>0{
            let idx=usize::try_from(h.sequence).ok().and_then(|n|n.checked_sub(1));
            let past=fs::read(journal).ok().and_then(|raw|idx.and_then(|i|
                raw.split(|b|*b==b'\n').nth(i)
                    .and_then(|line|serde_json::from_slice::<Receipt>(line).ok())));
            if let Some(r)=past{
                if r.receipt_sha256!=h.receipt_sha256||
                    r.challenge_nonce!=h.receipt_challenge_nonce||
                    r.enrollment_record_sha256!=h.enrollment_record_sha256||
                    r.checkpoint_bytes_sha256!=h.checkpoint_bytes_sha256||
                    r.witnessed_sequence!=h.witnessed_sequence||
                    r.custodian_id!=h.custodian_id||
                    r.custodian_epoch!=h.custodian_epoch{
                    reasons.push("HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE".into());
                }
                if h.sequence==policy.retained_sequence&&
                    h.receipt_sha256!=policy.retained_tip_sha256{
                    reasons.push("RETAINED_CHECKPOINT_TIP_MISMATCH".into());
                }
            }else{
                reasons.push("HISTORICAL_RECEIPT_UNAVAILABLE".into());
            }
        }
        if s.sequence==policy.retained_sequence&&h.sequence!=s.sequence{
            reasons.push("CHECKPOINT_NOT_AT_RETAINED_TIP".into());
        }
    }
    Verdict{documentary_consistent:reasons.is_empty(),reasons,
        observed_sequence,checkpoint_sequence:h.sequence,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
