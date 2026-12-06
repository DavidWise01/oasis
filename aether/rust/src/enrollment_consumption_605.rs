//! AETHER-605 — locally durable one-use AETHER-604 enrollment consumption.
//! Documentary consistency only. Journal and caller-held anchors share no proven
//! independent custody; do not authorize recovery or physical action.
use crate::{frozen_witness_readback_604::{self,Policy as EnrollmentPolicy,SignedEnrollment},
    witness_highwater_603::Policy as HighwaterPolicy,sha256_hex};
use serde::{Serialize,Deserialize};
use std::{collections::HashSet,fs::{self,OpenOptions},io::Write,path::{Path,PathBuf}};

pub const SCHEMA:&str="AETHER-605/enrollment-consumption-v1";
pub const GENESIS:&str="AETHER-605/GENESIS";
pub const MAX_JOURNAL_BYTES:u64=1_048_576;
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Receipt {
    pub schema:String,
    pub sequence:u64,
    pub previous_sha256:String,
    pub challenge_nonce:String,
    pub enrollment_record_sha256:String,
    pub signed_enrollment_bytes_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub predecessor_checkpoint_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub witnessed_sequence:u64,
    pub custodian_id:String,
    pub custodian_epoch:u64,
    pub receipt_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict {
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
    serde_json::to_vec(&(&r.schema,r.sequence,&r.previous_sha256,
        &r.challenge_nonce,&r.enrollment_record_sha256,
        &r.signed_enrollment_bytes_sha256,&r.checkpoint_bytes_sha256,
        &r.predecessor_checkpoint_sha256,&r.predecessor_enrollment_sha256,
        r.witnessed_sequence,&r.custodian_id,r.custodian_epoch))
        .map(|b|sha256_hex(&b)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub struct State{
    pub sequence:u64,
    pub tip_sha256:String,
    pub witnessed_sequence:u64,
    pub challenges:HashSet<String>,
    pub enrollments:HashSet<String>,
}
/// Strict no-repair readback: non-newline tail, gaps, chain edits, replay,
/// and decreases below any previously recorded highwater fail closed.
pub fn inspect(path:&Path)->Result<State,String>{
    let raw=match fs::read(path){
        Ok(b)=>b,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64>MAX_JOURNAL_BYTES{return Err("JOURNAL_CAPACITY_EXCEEDED".into());}
    if !raw.is_empty()&&!raw.ends_with(b"\n"){return Err("JOURNAL_TORN_TAIL".into());}
    let mut seq=0u64;let mut head=GENESIS.to_string();let mut highwater=0u64;
    let mut challenges=HashSet::new();let mut enrollments=HashSet::new();
    for line in raw.split(|b|*b==b'\n').filter(|v|!v.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"JOURNAL_INVALID_JSON")?;
        seq=seq.checked_add(1).ok_or("JOURNAL_SEQUENCE_OVERFLOW")?;
        if r.schema!=SCHEMA||r.sequence!=seq||r.previous_sha256!=head||
            !valid_sha(&r.enrollment_record_sha256)||
            !valid_sha(&r.signed_enrollment_bytes_sha256)||
            !valid_sha(&r.checkpoint_bytes_sha256)||
            !valid_sha(&r.predecessor_checkpoint_sha256)||
            !valid_sha(&r.predecessor_enrollment_sha256)||
            r.custodian_id.is_empty()||r.custodian_epoch==0||
            r.witnessed_sequence==0||
            receipt_hash(&r)?!=r.receipt_sha256{
            return Err("JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.witnessed_sequence<highwater{
            return Err("JOURNAL_HIGHWATER_ROLLBACK".into());
        }
        if r.challenge_nonce.is_empty()||!challenges.insert(r.challenge_nonce)||
            !enrollments.insert(r.enrollment_record_sha256){
            return Err("JOURNAL_HISTORY_REPLAY".into());
        }
        highwater=r.witnessed_sequence;head=r.receipt_sha256;
    }
    Ok(State{sequence:seq,tip_sha256:head,witnessed_sequence:highwater,
        challenges,enrollments})
}
struct Lock(PathBuf);
impl Drop for Lock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
/// Only one local writer may append at a time. Caller must hold a historically
/// retained tip and highwater independently of this mutable journal.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    history_602:&Path,checkpoint_a:&Path,checkpoint_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,enrollment_policy:&EnrollmentPolicy,
    consumption_challenge:&str,used_challenges:&[String],
    journal:&Path,expected_prior_head:&str,expected_prior_sequence:u64,
    externally_retained_highwater:u64,
)->Verdict{
    let lock_path=journal.with_extension("aether605.lock");
    let _file=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return hold("WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard=Lock(lock_path);
    let verified=frozen_witness_readback_604::assess(
        history_602,checkpoint_a,checkpoint_b,enrollment_a,enrollment_b,
        highwater_policy,enrollment_policy);
    if !verified.documentary_consistent||verified.independent_historical_custody||
        verified.operational_authority!="HOLD"{
        return hold(format!("READBACK_604_FAILED:{}",verified.reasons.join(",")));
    }
    if consumption_challenge.is_empty()||
        consumption_challenge==enrollment_policy.expected_enrollment_nonce||
        consumption_challenge==highwater_policy.expected_checkpoint_nonce||
        used_challenges.iter().any(|c|c==consumption_challenge){
        return hold("CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    let enrollment_bytes=match fs::read(enrollment_a){
        Ok(b)=>b,Err(_)=>return hold("ENROLLMENT_READ_FAILED"),
    };
    let signed:SignedEnrollment=match serde_json::from_slice(&enrollment_bytes){
        Ok(s)=>s,Err(_)=>return hold("ENROLLMENT_READBACK_INVALID"),
    };
    let record_hash=match frozen_witness_readback_604::enrollment_hash(&signed.record){
        Ok(h)=>h,Err(_)=>return hold("ENROLLMENT_DIGEST_FAILED"),
    };
    let state=match inspect(journal){Ok(s)=>s,Err(e)=>return hold(e)};
    if state.tip_sha256!=expected_prior_head||state.sequence!=expected_prior_sequence{
        return hold("RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
    }
    if state.witnessed_sequence<externally_retained_highwater{
        return hold("JOURNAL_BELOW_RETAINED_HIGHWATER");
    }
    let witnessed=verified.witnessed_sequence.unwrap_or(0);
    if witnessed<state.witnessed_sequence||
       witnessed<externally_retained_highwater{
        return hold("PROPOSED_HIGHWATER_ROLLBACK");
    }
    if state.challenges.contains(consumption_challenge)||
       state.enrollments.contains(&record_hash){
        return hold("PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    let sequence=match state.sequence.checked_add(1){
        Some(v)=>v,None=>return hold("JOURNAL_SEQUENCE_OVERFLOW"),
    };
    let e=&signed.record;
    let mut receipt=Receipt{
        schema:SCHEMA.into(),sequence,previous_sha256:state.tip_sha256,
        challenge_nonce:consumption_challenge.into(),enrollment_record_sha256:record_hash,
        signed_enrollment_bytes_sha256:sha256_hex(&enrollment_bytes),
        checkpoint_bytes_sha256:e.checkpoint_bytes_sha256.clone(),
        predecessor_checkpoint_sha256:e.predecessor_checkpoint_sha256.clone(),
        predecessor_enrollment_sha256:e.predecessor_enrollment_sha256.clone(),
        witnessed_sequence:witnessed,custodian_id:e.custodian_id.clone(),
        custodian_epoch:e.epoch,receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match receipt_hash(&receipt){
        Ok(h)=>h,Err(e)=>return hold(e),
    };
    let mut encoded=match serde_json::to_vec(&receipt){
        Ok(b)=>b,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    encoded.push(b'\n');
    let length=match fs::metadata(journal){
        Ok(m)=>m.len(),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>0,
        Err(_)=>return hold("JOURNAL_METADATA_FAILED"),
    };
    if length.checked_add(encoded.len() as u64)
        .is_none_or(|n|n>MAX_JOURNAL_BYTES){
        return hold("JOURNAL_CAPACITY_EXCEEDED");
    }
    let mut output=match OpenOptions::new().create(true).append(true).open(journal){
        Ok(o)=>o,Err(_)=>return hold("JOURNAL_OPEN_FAILED"),
    };
    if output.write_all(&encoded).is_err()||output.sync_all().is_err(){
        return hold("JOURNAL_WRITE_FAILED");
    }
    match inspect(journal){
        Ok(s) if s.sequence==sequence&&s.tip_sha256==receipt.receipt_sha256&&
            s.witnessed_sequence==witnessed=>Verdict{
            documentary_consistent:true,consumed:true,reasons:vec![],
            local_tip_sha256:Some(s.tip_sha256),
            witnessed_sequence:Some(witnessed),
            independent_historical_custody:false,
            operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false,
        },
        _=>hold("JOURNAL_READBACK_FAILED"),
    }
}
