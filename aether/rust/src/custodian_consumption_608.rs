//! AETHER-608: durable, one-use consumption of AETHER-607 signed enrollment.
//! Local documentary admission only; no independent historical custody or ACT.
use crate::{
    enrollment_highwater_606::Policy as HighwaterPolicy,
    frozen_consumption_readback_607::{self,Policy as EnrollmentPolicy,SignedEnrollment},
    sha256_hex,
};
use serde::{Deserialize,Serialize};
use std::{
    collections::HashSet,
    fs::{self,OpenOptions},
    io::Write,
    path::{Path,PathBuf},
};
pub const SCHEMA:&str="AETHER-608/frozen-custodian-enrollment-consumption-v1";
pub const GENESIS:&str="AETHER-608/GENESIS";
pub const MAX_JOURNAL_BYTES:u64=1_048_576;

#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Receipt {
    pub schema:String,
    pub sequence:u64,
    pub previous_sha256:String,
    pub challenge_nonce:String,
    pub enrollment_record_sha256:String,
    pub signed_enrollment_bytes_sha256:String,
    pub highwater_bytes_sha256:String,
    pub predecessor_checkpoint_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub historical_receipt_sha256:String,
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
fn valid_sha(v:&str)->bool{
    v.len()==64&&v.bytes().all(|b|b.is_ascii_hexdigit())&&v==v.to_ascii_lowercase()
}
fn receipt_hash(r:&Receipt)->Result<String,String>{
    serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.challenge_nonce,
        &r.enrollment_record_sha256,&r.signed_enrollment_bytes_sha256,
        &r.highwater_bytes_sha256,&r.predecessor_checkpoint_sha256,
        &r.predecessor_enrollment_sha256,&r.historical_receipt_sha256,
        r.witnessed_sequence,&r.custodian_id,r.custodian_epoch))
        .map(|b|sha256_hex(&b)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub struct State {
    pub sequence:u64,
    pub head:String,
    pub witnessed_sequence:u64,
    pub used_challenges:HashSet<String>,
    pub used_enrollments:HashSet<String>,
}
pub fn inspect(journal:&Path)->Result<State,String>{
    let raw=match fs::read(journal){
        Ok(b)=>b,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64>MAX_JOURNAL_BYTES{return Err("JOURNAL_CAPACITY_EXCEEDED".into());}
    if !raw.is_empty()&&!raw.ends_with(b"\n"){return Err("JOURNAL_TORN_TAIL".into());}
    let mut sequence=0u64;
    let mut head=GENESIS.to_string();
    let mut witnessed_sequence=0u64;
    let mut used_challenges=HashSet::new();
    let mut used_enrollments=HashSet::new();
    for line in raw.split(|b|*b==b'\n').filter(|l|!l.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"JOURNAL_INVALID_JSON")?;
        sequence=sequence.checked_add(1).ok_or("JOURNAL_SEQUENCE_OVERFLOW")?;
        if r.schema!=SCHEMA||r.sequence!=sequence||r.previous_sha256!=head||
            !valid_sha(&r.enrollment_record_sha256)||
            !valid_sha(&r.signed_enrollment_bytes_sha256)||
            !valid_sha(&r.highwater_bytes_sha256)||
            !valid_sha(&r.predecessor_checkpoint_sha256)||
            !valid_sha(&r.predecessor_enrollment_sha256)||
            !valid_sha(&r.historical_receipt_sha256)||
            r.witnessed_sequence==0||r.custodian_epoch==0||r.custodian_id.is_empty()||
            receipt_hash(&r)?!=r.receipt_sha256{
            return Err("JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.witnessed_sequence<witnessed_sequence{
            return Err("JOURNAL_HIGHWATER_ROLLBACK".into());
        }
        if r.challenge_nonce.is_empty()||!used_challenges.insert(r.challenge_nonce)||
            !used_enrollments.insert(r.enrollment_record_sha256){
            return Err("JOURNAL_HISTORY_REPLAY".into());
        }
        witnessed_sequence=r.witnessed_sequence;
        head=r.receipt_sha256;
    }
    Ok(State{sequence,head,witnessed_sequence,used_challenges,used_enrollments})
}
// A lock conflict never deletes the other writer's lock. Stale locks require
// explicit external recovery; a claim of process death does not grant admission.
struct Lock(PathBuf);
impl Drop for Lock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
#[allow(clippy::too_many_arguments)]
pub fn consume(
    history_605:&Path,
    highwater_a:&Path,highwater_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,enrollment_policy:&EnrollmentPolicy,
    consume_challenge:&str,externally_used_challenges:&[String],
    journal:&Path,expected_prior_head:&str,expected_prior_sequence:u64,
    retained_minimum_highwater:u64,
)->Verdict {
    let lock=journal.with_extension("aether608.lock");
    let _file=match OpenOptions::new().create_new(true).write(true).open(&lock){
        Ok(v)=>v,Err(_)=>return hold("WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard=Lock(lock);
    let verified=frozen_consumption_readback_607::assess(
        history_605,highwater_a,highwater_b,enrollment_a,enrollment_b,
        highwater_policy,enrollment_policy);
    if !verified.documentary_consistent||verified.independent_historical_custody||
        verified.operational_authority!="HOLD"{
        return hold(format!("READBACK_607_FAILED:{}",verified.reasons.join(",")));
    }
    if consume_challenge.is_empty()||
        consume_challenge==enrollment_policy.expected_enrollment_challenge||
        consume_challenge==highwater_policy.expected_checkpoint_challenge||
        externally_used_challenges.iter().any(|s|s==consume_challenge){
        return hold("CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    let signed_bytes=match fs::read(enrollment_a){
        Ok(b)=>b,Err(_)=>return hold("ENROLLMENT_READ_FAILED"),
    };
    let signed:SignedEnrollment=match serde_json::from_slice(&signed_bytes){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_READBACK_INVALID"),
    };
    // Check the exact same bytes after assessment, not just parsed equivalence.
    if fs::read(enrollment_b).ok().as_deref()!=Some(signed_bytes.as_slice()){
        return hold("ENROLLMENT_CHANGED_DURING_ASSESSMENT");
    }
    let record_hash=match frozen_consumption_readback_607::enrollment_hash(&signed.record){
        Ok(h)=>h,Err(_)=>return hold("ENROLLMENT_HASH_FAILED"),
    };
    if record_hash!=enrollment_policy.pinned_enrollment_sha256||
        sha256_hex(&signed_bytes)!=sha256_hex(&fs::read(enrollment_b).unwrap_or_default()){
        return hold("ENROLLMENT_PIN_CHANGED_DURING_ASSESSMENT");
    }
    let state=match inspect(journal){Ok(v)=>v,Err(e)=>return hold(e)};
    if state.sequence!=expected_prior_sequence||state.head!=expected_prior_head{
        return hold("RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
    }
    if state.witnessed_sequence<retained_minimum_highwater{
        return hold("JOURNAL_BELOW_RETAINED_HIGHWATER");
    }
    let witnessed=verified.witnessed_sequence.unwrap_or(0);
    if witnessed==0||witnessed<retained_minimum_highwater||
        witnessed<state.witnessed_sequence{
        return hold("PROPOSED_HIGHWATER_ROLLBACK");
    }
    if state.used_challenges.contains(consume_challenge)||
        state.used_enrollments.contains(&record_hash){
        return hold("PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    let sequence=match state.sequence.checked_add(1){
        Some(n)=>n,None=>return hold("JOURNAL_SEQUENCE_OVERFLOW"),
    };
    let e=&signed.record;
    let mut receipt=Receipt{
        schema:SCHEMA.into(),sequence,previous_sha256:state.head,
        challenge_nonce:consume_challenge.into(),
        enrollment_record_sha256:record_hash,
        signed_enrollment_bytes_sha256:sha256_hex(&signed_bytes),
        highwater_bytes_sha256:e.checkpoint_bytes_sha256.clone(),
        predecessor_checkpoint_sha256:e.predecessor_checkpoint_sha256.clone(),
        predecessor_enrollment_sha256:e.predecessor_enrollment_sha256.clone(),
        historical_receipt_sha256:e.historical_receipt_sha256.clone(),
        witnessed_sequence:witnessed,custodian_id:e.custodian_id.clone(),
        custodian_epoch:e.epoch,receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match receipt_hash(&receipt){
        Ok(h)=>h,Err(e)=>return hold(e),
    };
    let mut line=match serde_json::to_vec(&receipt){
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    line.push(b'\n');
    let size=match fs::metadata(journal){
        Ok(v)=>v.len(),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>0,
        Err(_)=>return hold("JOURNAL_METADATA_FAILED"),
    };
    if size.checked_add(line.len() as u64)
        .is_none_or(|size|size>MAX_JOURNAL_BYTES){
        return hold("JOURNAL_CAPACITY_EXCEEDED");
    }
    let mut file=match OpenOptions::new().create(true).append(true).open(journal){
        Ok(f)=>f,Err(_)=>return hold("JOURNAL_OPEN_FAILED"),
    };
    if file.write_all(&line).is_err()||file.sync_all().is_err(){
        return hold("JOURNAL_WRITE_FAILED");
    }
    match inspect(journal){
        Ok(s) if s.sequence==sequence&&s.head==receipt.receipt_sha256&&
            s.witnessed_sequence==witnessed=>Verdict{
            documentary_consistent:true,consumed:true,reasons:vec![],
            local_tip_sha256:Some(s.head),witnessed_sequence:Some(witnessed),
            independent_historical_custody:false,operational_authority:"HOLD".into(),
            physical_act_allowed:false,may_recover:false,
        },
        _=>hold("JOURNAL_READBACK_FAILED"),
    }
}
