//! AETHER-614 — durable one-use custody succession admission journal.
//! Locally append-only SHA-256 linked receipts; historical independence HOLD.
//! Never grant recovery, financial release, or physical-act authority.
use crate::{
    successor_highwater_612::Policy as HighwaterPolicy,
    frozen_custodian_succession_613::{self,Policy as CustodianPolicy,SignedEnrollment},
    sha256_hex,
};
use serde::{Deserialize,Serialize};
use std::{
    collections::HashSet,
    fs::{self,OpenOptions},
    io::Write,
    path::{Path,PathBuf},
};
pub const SCHEMA:&str="AETHER-614/custodian-succession-consumption-v1";
pub const GENESIS:&str="AETHER-614/GENESIS";
pub const MAX_JOURNAL_BYTES:u64=1_048_576;

#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Receipt{
    pub schema:String,
    pub ordinal:u64,
    pub previous_sha256:String,
    pub consumption_challenge:String,
    pub enrollment_record_sha256:String,
    pub signed_enrollment_bytes_sha256:String,
    pub checkpoint_bytes_sha256:String,
    pub predecessor_checkpoint_sha256:String,
    pub predecessor_enrollment_sha256:String,
    pub predecessor_successor_id:String,
    pub predecessor_successor_key_sha256:String,
    pub historical_receipt_sha256:String,
    pub source_sequence:u64,
    pub original_source_sequence:u64,
    pub witnessed_sequence:u64,
    pub custodian_id:String,
    pub custodian_key_sha256:String,
    pub custodian_epoch:u64,
    pub receipt_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub consumed:bool,
    pub reasons:Vec<String>,
    pub local_tip_sha256:Option<String>,
    pub source_sequence:Option<u64>,
    pub witnessed_sequence:Option<u64>,
    pub independent_historical_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn hold(reason:impl Into<String>)->Verdict{
    Verdict{documentary_consistent:false,consumed:false,reasons:vec![reason.into()],
        local_tip_sha256:None,source_sequence:None,witnessed_sequence:None,
        independent_historical_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
fn sha(s:&str)->bool{
    s.len()==64&&s.bytes().all(|b|b.is_ascii_hexdigit())&&s==s.to_ascii_lowercase()
}
fn receipt_hash(r:&Receipt)->Result<String,String>{
    // Nested fixed-width tuples stay within serde's supported tuple arity.
    serde_json::to_vec(&(
        (
            &r.schema,r.ordinal,&r.previous_sha256,&r.consumption_challenge,
            &r.enrollment_record_sha256,&r.signed_enrollment_bytes_sha256,
            &r.checkpoint_bytes_sha256,&r.predecessor_checkpoint_sha256,
            &r.predecessor_enrollment_sha256
        ),
        (
            &r.predecessor_successor_id,&r.predecessor_successor_key_sha256,
            &r.historical_receipt_sha256,r.source_sequence,
            r.original_source_sequence,r.witnessed_sequence,
            &r.custodian_id,&r.custodian_key_sha256,r.custodian_epoch
        )
    ))
    .map(|b|sha256_hex(&b)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub struct State{
    pub ordinal:u64,
    pub head:String,
    pub source_sequence:u64,
    pub original_source_sequence:u64,
    pub witnessed_sequence:u64,
    pub challenges:HashSet<String>,
    pub enrollments:HashSet<String>,
    pub custodian_epochs:HashSet<(String,u64)>,
}
pub fn inspect(path:&Path)->Result<State,String>{
    let raw=match fs::read(path){
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64>MAX_JOURNAL_BYTES{return Err("JOURNAL_CAPACITY_EXCEEDED".into());}
    if !raw.is_empty()&&!raw.ends_with(b"\n"){return Err("JOURNAL_TORN_TAIL".into());}
    let mut ordinal=0u64;
    let mut head=GENESIS.to_string();
    let mut source_sequence=0u64;
    let mut original_source_sequence=0u64;
    let mut witnessed_sequence=0u64;
    let mut challenges=HashSet::new();
    let mut enrollments=HashSet::new();
    let mut custodian_epochs=HashSet::new();
    for line in raw.split(|b|*b==b'\n').filter(|l|!l.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"JOURNAL_INVALID_JSON")?;
        ordinal=ordinal.checked_add(1).ok_or("JOURNAL_ORDINAL_OVERFLOW")?;
        if r.schema!=SCHEMA||r.ordinal!=ordinal||r.previous_sha256!=head||
            r.source_sequence==0||r.original_source_sequence==0||
            r.witnessed_sequence==0||r.custodian_epoch==0||
            r.custodian_id.is_empty()||r.predecessor_successor_id.is_empty()||
            !sha(&r.enrollment_record_sha256)||
            !sha(&r.signed_enrollment_bytes_sha256)||
            !sha(&r.checkpoint_bytes_sha256)||
            !sha(&r.predecessor_checkpoint_sha256)||
            !sha(&r.predecessor_enrollment_sha256)||
            !sha(&r.predecessor_successor_key_sha256)||
            !sha(&r.historical_receipt_sha256)||
            !sha(&r.custodian_key_sha256)||
            receipt_hash(&r)?!=r.receipt_sha256{
            return Err("JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.source_sequence<source_sequence||
            r.original_source_sequence<original_source_sequence||
            r.witnessed_sequence<witnessed_sequence{
            return Err("JOURNAL_HIGHWATER_ROLLBACK".into());
        }
        if r.consumption_challenge.is_empty()||
            !challenges.insert(r.consumption_challenge)||
            !enrollments.insert(r.enrollment_record_sha256)||
            !custodian_epochs.insert((r.custodian_id,r.custodian_epoch)){
            return Err("JOURNAL_HISTORY_REPLAY_OR_COMPETING_CUSTODIAN".into());
        }
        source_sequence=r.source_sequence;
        original_source_sequence=r.original_source_sequence;
        witnessed_sequence=r.witnessed_sequence;
        head=r.receipt_sha256;
    }
    Ok(State{ordinal,head,source_sequence,original_source_sequence,
        witnessed_sequence,challenges,enrollments,custodian_epochs})
}
struct Lock(PathBuf);
impl Drop for Lock{
    fn drop(&mut self){let _=fs::remove_file(&self.0);}
}
#[allow(clippy::too_many_arguments)]
pub fn consume(
    journal_611:&Path,
    checkpoint_a:&Path,checkpoint_b:&Path,
    enrollment_a:&Path,enrollment_b:&Path,
    highwater_policy:&HighwaterPolicy,custodian_policy:&CustodianPolicy,
    challenge:&str,externally_used_challenges:&[String],
    journal:&Path,expected_prior_head:&str,expected_prior_ordinal:u64,
    retained_minimum_source_sequence:u64,
    retained_minimum_original_source_sequence:u64,
    retained_minimum_witnessed_sequence:u64,
)->Verdict{
    let lock=journal.with_extension("aether614.lock");
    let _lockfile=match OpenOptions::new().create_new(true).write(true).open(&lock){
        Ok(f)=>f,Err(_)=>return hold("WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard=Lock(lock);
    let paths=[checkpoint_a,checkpoint_b,enrollment_a,enrollment_b];
    let before:Option<Vec<Vec<u8>>>=paths.iter().map(|p|fs::read(p).ok()).collect();
    let Some(before)=before else{return hold("SOURCE_ACQUISITION_MISSING");};
    let verified=frozen_custodian_succession_613::assess(
        journal_611,checkpoint_a,checkpoint_b,enrollment_a,enrollment_b,
        highwater_policy,custodian_policy);
    if !verified.documentary_consistent||verified.independent_historical_custody||
        verified.operational_authority!="HOLD"{
        return hold(format!("READBACK_613_FAILED:{}",verified.reasons.join(",")));
    }
    if paths.iter().zip(&before).any(|(p,b)|
        fs::read(p).ok().as_deref()!=Some(b.as_slice())){
        return hold("SOURCE_CHANGED_DURING_ASSESSMENT");
    }
    if challenge.is_empty()||challenge==custodian_policy.expected_challenge_nonce||
        challenge==highwater_policy.expected_checkpoint_challenge||
        externally_used_challenges.iter().any(|c|c==challenge){
        return hold("CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    let signed:SignedEnrollment=match serde_json::from_slice(&before[2]){
        Ok(e)=>e,Err(_)=>return hold("ENROLLMENT_READBACK_INVALID"),
    };
    let e=&signed.record;
    let enrollment_hash=match frozen_custodian_succession_613::enrollment_hash(e){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_HASH_FAILED"),
    };
    if enrollment_hash!=custodian_policy.pinned_enrollment_sha256||
        sha256_hex(&before[0])!=custodian_policy.pinned_checkpoint_bytes_sha256{
        return hold("FROZEN_SOURCE_PIN_CHANGED");
    }
    let state=match inspect(journal){Ok(v)=>v,Err(e)=>return hold(e)};
    if state.ordinal!=expected_prior_ordinal||state.head!=expected_prior_head{
        return hold("RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
    }
    if state.source_sequence<retained_minimum_source_sequence||
       state.original_source_sequence<retained_minimum_original_source_sequence||
       state.witnessed_sequence<retained_minimum_witnessed_sequence{
        return hold("JOURNAL_BELOW_RETAINED_HIGHWATER");
    }
    if e.sequence<state.source_sequence||e.source_sequence<state.original_source_sequence||
       e.witnessed_sequence<state.witnessed_sequence||
       e.sequence<retained_minimum_source_sequence||
       e.source_sequence<retained_minimum_original_source_sequence||
       e.witnessed_sequence<retained_minimum_witnessed_sequence{
        return hold("PROPOSED_HIGHWATER_ROLLBACK");
    }
    if state.challenges.contains(challenge)||
       state.enrollments.contains(&enrollment_hash)||
       state.custodian_epochs.contains(&(e.custodian_id.clone(),e.epoch)){
        return hold("PERSISTENT_CHALLENGE_ENROLLMENT_OR_CUSTODIAN_REPLAY");
    }
    let ordinal=match state.ordinal.checked_add(1){
        Some(n)=>n,None=>return hold("JOURNAL_ORDINAL_OVERFLOW"),
    };
    let mut receipt=Receipt{
        schema:SCHEMA.into(),ordinal,previous_sha256:state.head,
        consumption_challenge:challenge.into(),
        enrollment_record_sha256:enrollment_hash,
        signed_enrollment_bytes_sha256:sha256_hex(&before[2]),
        checkpoint_bytes_sha256:sha256_hex(&before[0]),
        predecessor_checkpoint_sha256:e.predecessor_checkpoint_sha256.clone(),
        predecessor_enrollment_sha256:e.predecessor_enrollment_sha256.clone(),
        predecessor_successor_id:e.predecessor_successor_id.clone(),
        predecessor_successor_key_sha256:e.predecessor_successor_key_sha256.clone(),
        historical_receipt_sha256:e.historical_receipt_sha256.clone(),
        source_sequence:e.sequence,original_source_sequence:e.source_sequence,
        witnessed_sequence:e.witnessed_sequence,
        custodian_id:e.custodian_id.clone(),
        custodian_key_sha256:e.custodian_key_sha256.clone(),
        custodian_epoch:e.epoch,receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match receipt_hash(&receipt){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    let mut raw=match serde_json::to_vec(&receipt){
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    raw.push(b'\n');
    let len=match fs::metadata(journal){
        Ok(m)=>m.len(),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>0,
        Err(_)=>return hold("JOURNAL_METADATA_FAILED"),
    };
    if len.checked_add(raw.len() as u64)
        .is_none_or(|n|n>MAX_JOURNAL_BYTES){
        return hold("JOURNAL_CAPACITY_EXCEEDED");
    }
    let mut file=match OpenOptions::new().create(true).append(true).open(journal){
        Ok(f)=>f,Err(_)=>return hold("JOURNAL_OPEN_FAILED"),
    };
    if file.write_all(&raw).is_err()||file.sync_all().is_err(){
        return hold("JOURNAL_WRITE_FAILED");
    }
    match inspect(journal){
        Ok(s) if s.ordinal==ordinal&&s.head==receipt.receipt_sha256&&
            s.source_sequence==e.sequence&&
            s.original_source_sequence==e.source_sequence&&
            s.witnessed_sequence==e.witnessed_sequence=>Verdict{
                documentary_consistent:true,consumed:true,reasons:vec![],
                local_tip_sha256:Some(s.head),
                source_sequence:Some(s.source_sequence),
                witnessed_sequence:Some(s.witnessed_sequence),
                independent_historical_custody:false,
                operational_authority:"HOLD".into(),
                physical_act_allowed:false,may_recover:false,
            },
        _=>hold("JOURNAL_READBACK_FAILED"),
    }
}
