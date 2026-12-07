//! AETHER-611 — durable one-use successor enrollment consumption.
//! Local append/readback is documentary-only, not independent finality.
use crate::{
    custodian_highwater_609::Policy as HighwaterPolicy,
    frozen_successor_readback_610::{self,Policy as SuccessorPolicy,SignedEnrollment},
    sha256_hex,
};
use serde::{Deserialize,Serialize};
use std::{
    collections::HashSet,
    fs::{self,OpenOptions},
    io::Write,
    path::{Path,PathBuf},
};
pub const SCHEMA:&str="AETHER-611/successor-enrollment-consumption-v1";
pub const GENESIS:&str="AETHER-611/GENESIS";
pub const MAX_JOURNAL_BYTES:u64=1_048_576;

#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Receipt{
    pub schema:String,
    pub sequence:u64,
    pub previous_sha256:String,
    pub consumption_challenge:String,
    pub enrollment_record_sha256:String,
    pub signed_enrollment_bytes_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub predecessor_highwater_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub historical_receipt_sha256:String,
    pub source_sequence:u64,
    pub witnessed_sequence:u64,
    pub successor_id:String,
    pub successor_key_sha256:String,
    pub successor_epoch:u64,
    pub receipt_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub consumed:bool,
    pub reasons:Vec<String>,
    pub local_tip_sha256:Option<String>,
    pub witnessed_sequence:Option<u64>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn hold(reason:impl Into<String>)->Verdict{
    Verdict{documentary_consistent:false,consumed:false,reasons:vec![reason.into()],
        local_tip_sha256:None,witnessed_sequence:None,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
fn receipt_hash(r:&Receipt)->Result<String,String>{
    serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.consumption_challenge,
        &r.enrollment_record_sha256,&r.signed_enrollment_bytes_sha256,
        &r.checkpoint_bytes_sha256,&r.predecessor_highwater_sha256,
        &r.predecessor_enrollment_sha256,&r.historical_receipt_sha256,
        r.source_sequence,r.witnessed_sequence,&r.successor_id,
        &r.successor_key_sha256,r.successor_epoch))
        .map(|raw|sha256_hex(&raw)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub struct State{
    pub sequence:u64,
    pub head:String,
    pub source_sequence:u64,
    pub witnessed_sequence:u64,
    pub challenges:HashSet<String>,
    pub enrollments:HashSet<String>,
    pub successor_epochs:HashSet<(String,u64)>,
}
pub fn inspect(path:&Path)->Result<State,String>{
    let raw=match fs::read(path){
        Ok(raw)=>raw,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64>MAX_JOURNAL_BYTES{return Err("JOURNAL_CAPACITY_EXCEEDED".into());}
    if !raw.is_empty()&&!raw.ends_with(b"\n"){return Err("JOURNAL_TORN_TAIL".into());}
    let mut sequence=0u64;
    let mut head=GENESIS.to_string();
    let mut source_sequence=0u64;
    let mut witnessed_sequence=0u64;
    let mut challenges=HashSet::new();
    let mut enrollments=HashSet::new();
    let mut successor_epochs=HashSet::new();
    for line in raw.split(|b|*b==b'\n').filter(|line|!line.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"JOURNAL_INVALID_JSON")?;
        sequence=sequence.checked_add(1).ok_or("JOURNAL_SEQUENCE_OVERFLOW")?;
        if r.schema!=SCHEMA||r.sequence!=sequence||r.previous_sha256!=head||
            r.source_sequence==0||r.witnessed_sequence==0||
            r.successor_id.is_empty()||r.successor_epoch==0||
            !valid_sha(&r.enrollment_record_sha256)||
            !valid_sha(&r.signed_enrollment_bytes_sha256)||
            !valid_sha(&r.checkpoint_bytes_sha256)||
            !valid_sha(&r.predecessor_highwater_sha256)||
            !valid_sha(&r.predecessor_enrollment_sha256)||
            !valid_sha(&r.historical_receipt_sha256)||
            !valid_sha(&r.successor_key_sha256)||
            receipt_hash(&r)?!=r.receipt_sha256{
            return Err("JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.source_sequence<source_sequence||r.witnessed_sequence<witnessed_sequence{
            return Err("JOURNAL_HIGHWATER_ROLLBACK".into());
        }
        if r.consumption_challenge.is_empty()||
            !challenges.insert(r.consumption_challenge)||
            !enrollments.insert(r.enrollment_record_sha256)||
            !successor_epochs.insert((r.successor_id,r.successor_epoch)){
            return Err("JOURNAL_HISTORY_REPLAY_OR_COMPETING_SUCCESSOR".into());
        }
        source_sequence=r.source_sequence;
        witnessed_sequence=r.witnessed_sequence;
        head=r.receipt_sha256;
    }
    Ok(State{sequence,head,source_sequence,witnessed_sequence,
        challenges,enrollments,successor_epochs})
}
struct Lock(PathBuf);
impl Drop for Lock{
    fn drop(&mut self){let _=fs::remove_file(&self.0);}
}
#[allow(clippy::too_many_arguments)]
pub fn consume(
    journal_608:&Path,
    highwater_a:&Path,highwater_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,successor_policy:&SuccessorPolicy,
    consumption_challenge:&str,externally_used_challenges:&[String],
    journal:&Path,expected_prior_head:&str,expected_prior_sequence:u64,
    retained_minimum_source_sequence:u64,retained_minimum_witnessed_sequence:u64,
)->Verdict{
    let lock_path=journal.with_extension("aether611.lock");
    let _lock_file=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return hold("WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard=Lock(lock_path);
    // Capture exact input bytes before validation, then fail if any change.
    let inputs=[highwater_a,highwater_b,enrollment_a,enrollment_b];
    let before:Option<Vec<Vec<u8>>>=inputs.iter()
        .map(|p|fs::read(p).ok()).collect();
    let Some(before)=before else{return hold("SOURCE_ACQUISITION_MISSING");};
    let verified=frozen_successor_readback_610::assess(
        journal_608,highwater_a,highwater_b,enrollment_a,enrollment_b,
        highwater_policy,successor_policy);
    if !verified.documentary_consistent||verified.independent_historical_custody||
        verified.operational_authority!="HOLD"{
        return hold(format!("READBACK_610_FAILED:{}",verified.reasons.join(",")));
    }
    if inputs.iter().zip(&before).any(|(path,bytes)|
        fs::read(path).ok().as_deref()!=Some(bytes.as_slice())){
        return hold("SOURCE_CHANGED_DURING_ASSESSMENT");
    }
    if consumption_challenge.is_empty()||
        consumption_challenge==successor_policy.expected_challenge_nonce||
        consumption_challenge==highwater_policy.expected_checkpoint_challenge||
        externally_used_challenges.iter().any(|v|v==consumption_challenge){
        return hold("CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    let signed:SignedEnrollment=match serde_json::from_slice(&before[2]){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_READBACK_INVALID"),
    };
    let record_hash=match frozen_successor_readback_610::enrollment_hash(&signed.record){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_HASH_FAILED"),
    };
    if record_hash!=successor_policy.pinned_enrollment_sha256{
        return hold("ENROLLMENT_PIN_CHANGED");
    }
    let state=match inspect(journal){Ok(v)=>v,Err(e)=>return hold(e)};
    if state.sequence!=expected_prior_sequence||state.head!=expected_prior_head{
        return hold("RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
    }
    if state.source_sequence<retained_minimum_source_sequence||
       state.witnessed_sequence<retained_minimum_witnessed_sequence{
        return hold("JOURNAL_BELOW_RETAINED_HIGHWATER");
    }
    let e=&signed.record;
    if e.sequence<state.source_sequence||
       e.sequence<retained_minimum_source_sequence||
       e.witnessed_sequence<state.witnessed_sequence||
       e.witnessed_sequence<retained_minimum_witnessed_sequence{
        return hold("PROPOSED_HIGHWATER_ROLLBACK");
    }
    if state.challenges.contains(consumption_challenge)||
       state.enrollments.contains(&record_hash)||
       state.successor_epochs.contains(&(e.successor_id.clone(),e.epoch)){
        return hold("PERSISTENT_CHALLENGE_ENROLLMENT_OR_SUCCESSOR_REPLAY");
    }
    let sequence=match state.sequence.checked_add(1){
        Some(n)=>n,None=>return hold("JOURNAL_SEQUENCE_OVERFLOW"),
    };
    let mut receipt=Receipt{
        schema:SCHEMA.into(),sequence,previous_sha256:state.head,
        consumption_challenge:consumption_challenge.into(),
        enrollment_record_sha256:record_hash,
        signed_enrollment_bytes_sha256:sha256_hex(&before[2]),
        checkpoint_bytes_sha256:sha256_hex(&before[0]),
        predecessor_highwater_sha256:e.predecessor_highwater_sha256.clone(),
        predecessor_enrollment_sha256:e.predecessor_enrollment_sha256.clone(),
        historical_receipt_sha256:e.receipt_sha256.clone(),
        source_sequence:e.sequence,witnessed_sequence:e.witnessed_sequence,
        successor_id:e.successor_id.clone(),successor_key_sha256:e.successor_key_sha256.clone(),
        successor_epoch:e.epoch,receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match receipt_hash(&receipt){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    let mut raw=match serde_json::to_vec(&receipt){
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    raw.push(b'\n');
    let current_size=match fs::metadata(journal){
        Ok(m)=>m.len(),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>0,
        Err(_)=>return hold("JOURNAL_METADATA_FAILED"),
    };
    if current_size.checked_add(raw.len() as u64)
        .is_none_or(|n|n>MAX_JOURNAL_BYTES){
        return hold("JOURNAL_CAPACITY_EXCEEDED");
    }
    // Local lock excludes cooperating writers only. No claim of durable
    // independent or atomic cross-store finality is made.
    let mut output=match OpenOptions::new().create(true).append(true).open(journal){
        Ok(v)=>v,Err(_)=>return hold("JOURNAL_OPEN_FAILED"),
    };
    if output.write_all(&raw).is_err()||output.sync_all().is_err(){
        return hold("JOURNAL_WRITE_FAILED");
    }
    match inspect(journal){
        Ok(s) if s.sequence==sequence&&s.head==receipt.receipt_sha256&&
            s.source_sequence==e.sequence&&s.witnessed_sequence==e.witnessed_sequence=>
            Verdict{documentary_consistent:true,consumed:true,reasons:vec![],
                local_tip_sha256:Some(s.head),witnessed_sequence:Some(s.witnessed_sequence),
                independent_historical_custody:false,operational_authority:"HOLD".into(),
                physical_act_allowed:false,may_recover:false},
        _=>hold("JOURNAL_READBACK_FAILED"),
    }
}
