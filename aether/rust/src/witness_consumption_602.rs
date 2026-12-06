//! AETHER-602: locally durable one-use witness-enrollment consumption.
//! Trust pins and predecessor head remain caller-supplied. Documentary PASS
//! never grants independent historical custody or operational finality.
use crate::{
    acquisition_highwater_600::Policy as HighwaterPolicy,
    frozen_acquisition_readback_601::{self, Policy as EnrollmentPolicy, SignedEnrollment},
    sha256_hex,
};
use serde::{Deserialize, Serialize};
use std::{collections::HashSet, fs::{self,OpenOptions}, io::Write, path::{Path,PathBuf}};
pub const SCHEMA:&str="AETHER-602/frozen-witness-consumption-v1";
pub const GENESIS:&str="AETHER-602/GENESIS";
pub const MAX_JOURNAL_BYTES:u64=1_048_576;
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Receipt{
    pub schema:String,pub sequence:u64,pub previous_sha256:String,
    pub challenge_nonce:String,pub witness_id:String,pub witness_epoch:u64,
    pub signed_enrollment_sha256:String,pub enrollment_record_sha256:String,
    pub frozen_highwater_sha256:String,pub predecessor_enrollment_sha256:String,
    pub receipt_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,pub consumed:bool,pub reasons:Vec<String>,
    pub local_tip_sha256:Option<String>,pub independent_historical_custody:bool,
    pub operational_authority:String,pub physical_act_allowed:bool,pub may_recover:bool,
}
fn hold(reason:impl Into<String>)->Verdict{
    Verdict{documentary_consistent:false,consumed:false,reasons:vec![reason.into()],
        local_tip_sha256:None,independent_historical_custody:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false}
}
fn valid_sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
fn receipt_hash(r:&Receipt)->Result<String,String>{
    serde_json::to_vec(&(&r.schema,r.sequence,&r.previous_sha256,
        &r.challenge_nonce,&r.witness_id,r.witness_epoch,
        &r.signed_enrollment_sha256,&r.enrollment_record_sha256,
        &r.frozen_highwater_sha256,&r.predecessor_enrollment_sha256))
        .map(|v|sha256_hex(&v)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect(path:&Path)->Result<(u64,String,HashSet<String>,HashSet<String>),String>{
    let raw=match fs::read(path){
        Ok(bytes)=>bytes,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64>MAX_JOURNAL_BYTES{return Err("JOURNAL_CAPACITY_EXCEEDED".into());}
    if !raw.is_empty()&&!raw.ends_with(b"\n"){return Err("JOURNAL_TORN_TAIL".into());}
    let mut seq=0_u64;
    let mut head=GENESIS.to_string();
    let mut challenges=HashSet::new();
    let mut enrollments=HashSet::new();
    let mut identities=HashSet::new();
    for line in raw.split(|b|*b==b'\n').filter(|b|!b.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"JOURNAL_INVALID_JSON")?;
        seq=seq.checked_add(1).ok_or("JOURNAL_SEQUENCE_OVERFLOW")?;
        if r.schema!=SCHEMA||r.sequence!=seq||r.previous_sha256!=head||
            r.witness_id.is_empty()||r.witness_epoch==0||
            !valid_sha(&r.signed_enrollment_sha256)||
            !valid_sha(&r.enrollment_record_sha256)||
            !valid_sha(&r.frozen_highwater_sha256)||
            !valid_sha(&r.predecessor_enrollment_sha256)||
            receipt_hash(&r)?!=r.receipt_sha256{
            return Err("JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.challenge_nonce.is_empty()||!challenges.insert(r.challenge_nonce)||
            !enrollments.insert(r.enrollment_record_sha256)||
            !identities.insert((r.witness_id,r.witness_epoch)){
            return Err("JOURNAL_HISTORY_REPLAY".into());
        }
        head=r.receipt_sha256;
    }
    Ok((seq,head,challenges,enrollments))
}
struct Lock(PathBuf);
impl Drop for Lock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
#[allow(clippy::too_many_arguments)]
pub fn consume(
    history_599:&Path,highwater_a:&Path,highwater_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,enrollment_policy:&EnrollmentPolicy,
    challenge_nonce:&str,used_challenges:&[String],
    journal:&Path,expected_prior_head:&str,
)->Verdict{
    let lock_path=journal.with_extension("aether602.lock");
    let _lock=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return hold("WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard=Lock(lock_path);
    let verified=frozen_acquisition_readback_601::assess(
        history_599,highwater_a,highwater_b,enrollment_a,enrollment_b,
        highwater_policy,enrollment_policy);
    if !verified.documentary_consistent||verified.independent_historical_custody||
        verified.operational_authority!="HOLD"{
        return hold(format!("READBACK_601_FAILED:{}",verified.reasons.join(",")));
    }
    if challenge_nonce.is_empty()||challenge_nonce==enrollment_policy.expected_nonce||
        challenge_nonce==highwater_policy.expected_witness_nonce||
        used_challenges.iter().any(|n|n==challenge_nonce){
        return hold("CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    let signed_bytes=match fs::read(enrollment_a){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_READ_FAILED"),
    };
    let signed:SignedEnrollment=match serde_json::from_slice(&signed_bytes){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_READBACK_INVALID"),
    };
    let enrollment_sha=match frozen_acquisition_readback_601::enrollment_hash(&signed.record){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_DIGEST_FAILED"),
    };
    let (seq,head,challenges,enrollments)=match inspect(journal){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    if head!=expected_prior_head{return hold("PRIOR_HEAD_MISMATCH");}
    if challenges.contains(challenge_nonce)||enrollments.contains(&enrollment_sha){
        return hold("PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    let sequence=match seq.checked_add(1){Some(v)=>v,None=>return hold("JOURNAL_SEQUENCE_OVERFLOW")};
    let mut receipt=Receipt{
        schema:SCHEMA.into(),sequence,previous_sha256:head,
        challenge_nonce:challenge_nonce.into(),witness_id:signed.record.witness_id,
        witness_epoch:signed.record.epoch,
        signed_enrollment_sha256:sha256_hex(&signed_bytes),
        enrollment_record_sha256:enrollment_sha,
        frozen_highwater_sha256:enrollment_policy.pinned_highwater_bytes_sha256.clone(),
        predecessor_enrollment_sha256:enrollment_policy.pinned_predecessor_enrollment_sha256.clone(),
        receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match receipt_hash(&receipt){Ok(v)=>v,Err(e)=>return hold(e)};
    let mut encoded=match serde_json::to_vec(&receipt){
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    encoded.push(b'\n');
    let length=match fs::metadata(journal){
        Ok(m)=>m.len(),Err(e) if e.kind()==std::io::ErrorKind::NotFound=>0,
        Err(_)=>return hold("JOURNAL_METADATA_FAILED"),
    };
    if length.checked_add(encoded.len() as u64)
        .is_none_or(|n|n>MAX_JOURNAL_BYTES){
        return hold("JOURNAL_CAPACITY_EXCEEDED");
    }
    let mut output=match OpenOptions::new().create(true).append(true).open(journal){
        Ok(v)=>v,Err(_)=>return hold("JOURNAL_OPEN_FAILED"),
    };
    if output.write_all(&encoded).is_err()||output.sync_all().is_err(){
        return hold("JOURNAL_WRITE_FAILED");
    }
    match inspect(journal){
        Ok((n,tip,_,_)) if n==sequence&&tip==receipt.receipt_sha256=>Verdict{
            documentary_consistent:true,consumed:true,reasons:vec![],
            local_tip_sha256:Some(tip),independent_historical_custody:false,
            operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false,
        },
        _=>hold("JOURNAL_READBACK_FAILED"),
    }
}
