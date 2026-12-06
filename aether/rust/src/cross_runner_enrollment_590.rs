//! AETHER-590 — dual signed runner readbacks, byte parity, and local one-use
//! challenge journal. Distinct keys and claimed control roots do NOT establish
//! separately administered historical custody. All successful outcomes HOLD.
use crate::{external_highwater_589::{self, Policy as EnrollmentPolicy},
    acquisition_highwater_588::Policy as HighwaterPolicy,
    sha256_hex, verifying_key, PublicJwk};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::{collections::HashSet, fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}};

pub const SCHEMA:&str="AETHER-590/signed-frozen-enrollment-runner-v1";
pub const JOURNAL_SCHEMA:&str="AETHER-590/cross-runner-consumption-v1";
pub const GENESIS:&str="AETHER-590/GENESIS";
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct RunnerClaim {
    pub schema:String,
    pub runner_id:String,
    pub declared_control_root:String,
    pub challenge_nonce:String,
    pub source_commit:String,
    pub highwater_bytes_sha256:String,
    pub enrollment_bytes_sha256:String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedRunner { pub record:RunnerClaim, pub signature_hex:String }
pub struct Input<'a> {
    pub acquired_highwater:&'a Path,
    pub enrollment_file:&'a Path,
    pub signed_runner:&'a SignedRunner,
    pub runner_key:&'a PublicJwk,
    pub pinned_runner_key_sha256:&'a str,
    pub expected_runner_id:&'a str,
    pub expected_nonce:&'a str,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema:String,
    pub sequence:u64,
    pub previous_sha256:String,
    pub challenge_a:String,
    pub challenge_b:String,
    pub enrollment_sha256:String,
    pub highwater_sha256:String,
    pub receipt_sha256:String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub consumed:bool,
    pub reasons:Vec<String>,
    pub receipt_sha256:Option<String>,
    pub independent_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn hold(reason:impl Into<String>)->Verdict {
    Verdict{documentary_consistent:false,consumed:false,reasons:vec![reason.into()],
        receipt_sha256:None,independent_custody:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false}
}
fn sha_valid(s:&str)->bool {
    s.len()==64 && s.bytes().all(|c|c.is_ascii_hexdigit()) && s==s.to_ascii_lowercase()
}
fn receipt_hash(r:&Receipt)->Result<String,String>{
    serde_json::to_vec(&(&r.schema,r.sequence,&r.previous_sha256,
        &r.challenge_a,&r.challenge_b,&r.enrollment_sha256,&r.highwater_sha256))
        .map(|v|sha256_hex(&v)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect(path:&Path)->Result<(u64,String,HashSet<String>),String>{
    let raw=match fs::read(path) {
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("CROSS_RUNNER_LEDGER_READ_FAILED".into()),
    };
    if !raw.is_empty()&&!raw.ends_with(b"\n"){return Err("CROSS_RUNNER_TORN_TAIL".into());}
    let mut seq=0u64;
    let mut head=GENESIS.to_string();
    let mut challenges=HashSet::new();
    for line in raw.split(|b|*b==b'\n').filter(|line|!line.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"CROSS_RUNNER_INVALID_JSON")?;
        seq=seq.checked_add(1).ok_or("CROSS_RUNNER_SEQUENCE_OVERFLOW")?;
        if r.schema!=JOURNAL_SCHEMA || r.sequence!=seq || r.previous_sha256!=head ||
            receipt_hash(&r)?!=r.receipt_sha256 || !sha_valid(&r.enrollment_sha256) ||
            !sha_valid(&r.highwater_sha256){
            return Err("CROSS_RUNNER_CHAIN_CORRUPTION".into());
        }
        if r.challenge_a.is_empty()||r.challenge_b.is_empty() ||
            !challenges.insert(r.challenge_a) || !challenges.insert(r.challenge_b){
            return Err("CROSS_RUNNER_CHALLENGE_REPLAY".into());
        }
        head=r.receipt_sha256;
    }
    Ok((seq,head,challenges))
}
fn validate_side(input:&Input<'_>, commit:&str, highwater_sha:&str,
    enrollment_sha:&str, side:&str)->Result<(),String>{
    let r=&input.signed_runner.record;
    let mismatch=|name:&str|format!("{side}:{name}");
    if r.schema!=SCHEMA || r.runner_id.is_empty() ||
        r.runner_id!=input.expected_runner_id ||
        r.declared_control_root.is_empty() || r.challenge_nonce.is_empty() ||
        r.challenge_nonce!=input.expected_nonce || r.source_commit!=commit {
        return Err(mismatch("RUNNER_IDENTITY_OR_NONCE_MISMATCH"));
    }
    if r.highwater_bytes_sha256!=highwater_sha || r.enrollment_bytes_sha256!=enrollment_sha {
        return Err(mismatch("RUNNER_READBACK_SHA_MISMATCH"));
    }
    if serde_json::to_vec(input.runner_key).ok().map(|v|sha256_hex(&v))
        .as_deref()!=Some(input.pinned_runner_key_sha256) ||
        !sha_valid(input.pinned_runner_key_sha256) {
        return Err(mismatch("RUNNER_KEY_PIN_MISMATCH"));
    }
    let signature=hex::decode(&input.signed_runner.signature_hex).ok()
        .and_then(|bytes|Signature::from_slice(&bytes).ok());
    match (verifying_key(input.runner_key),serde_json::to_vec(r),signature) {
        (Ok(key),Ok(message),Some(sig)) if key.verify(&message,&sig).is_ok()=>Ok(()),
        _=>Err(mismatch("RUNNER_SIGNATURE_INVALID")),
    }
}
struct LocalLock(PathBuf);
impl Drop for LocalLock { fn drop(&mut self) { let _=fs::remove_file(&self.0); } }
/// Verify two locally materialized acquired copies, then consume both runner
/// challenges into a hash-chained local journal. Failure is fail-closed.
/// This cannot prove that separate network acquisitions actually occurred.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    source_journal:&Path,
    a:&Input<'_>,
    b:&Input<'_>,
    highwater_policy:&HighwaterPolicy,
    enrollment_policy:&EnrollmentPolicy,
    expected_source_commit:&str,
    expected_prior_head:&str,
    local_journal:&Path,
)->Verdict {
    let lock_path=local_journal.with_extension("aether590.lock");
    let _lock=match OpenOptions::new().write(true).create_new(true).open(&lock_path) {
        Ok(v)=>v,Err(_)=>return hold("CROSS_RUNNER_LOCK_UNAVAILABLE"),
    };
    let _guard=LocalLock(lock_path);
    if expected_source_commit.len()!=40 ||
        !expected_source_commit.bytes().all(|c|c.is_ascii_hexdigit()){
        return hold("SOURCE_COMMIT_PIN_INVALID");
    }
    let raw_a=match fs::read(a.acquired_highwater){Ok(v)=>v,Err(_)=>return hold("A:HIGHWATER_MISSING")};
    let raw_b=match fs::read(b.acquired_highwater){Ok(v)=>v,Err(_)=>return hold("B:HIGHWATER_MISSING")};
    let ea=match fs::read(a.enrollment_file){Ok(v)=>v,Err(_)=>return hold("A:ENROLLMENT_MISSING")};
    let eb=match fs::read(b.enrollment_file){Ok(v)=>v,Err(_)=>return hold("B:ENROLLMENT_MISSING")};
    if raw_a!=raw_b || ea!=eb || raw_a.is_empty() || ea.is_empty() ||
        raw_a.len()>1_048_576 || ea.len()>1_048_576 {
        return hold("CROSS_RUNNER_FROZEN_BYTES_DIVERGENCE");
    }
    if a.signed_runner.record.runner_id==b.signed_runner.record.runner_id ||
        a.signed_runner.record.declared_control_root==b.signed_runner.record.declared_control_root ||
        a.signed_runner.record.challenge_nonce==b.signed_runner.record.challenge_nonce ||
        a.pinned_runner_key_sha256==b.pinned_runner_key_sha256 {
        return hold("RUNNER_IDENTITY_CONTROL_OR_CHALLENGE_COLLISION");
    }
    let highwater_sha=sha256_hex(&raw_a);
    let enrollment_sha=sha256_hex(&ea);
    if let Err(e)=validate_side(a,expected_source_commit,&highwater_sha,&enrollment_sha,"A"){
        return hold(e);
    }
    if let Err(e)=validate_side(b,expected_source_commit,&highwater_sha,&enrollment_sha,"B"){
        return hold(e);
    }
    for (side,input) in [("A",a),("B",b)] {
        let v=external_highwater_589::assess(
            source_journal,input.acquired_highwater,input.enrollment_file,
            highwater_policy,enrollment_policy);
        if !v.documentary_consistent||v.independent_historical_custody ||
            v.operational_authority!="HOLD" {
            return hold(format!("{side}:ENROLLMENT_589_FAILED:{}",v.reasons.join(",")));
        }
    }
    let (seq,head,challenges)=match inspect(local_journal){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    if head!=expected_prior_head{return hold("CROSS_RUNNER_PRIOR_HEAD_MISMATCH");}
    let nonce_a=&a.signed_runner.record.challenge_nonce;
    let nonce_b=&b.signed_runner.record.challenge_nonce;
    if challenges.contains(nonce_a)||challenges.contains(nonce_b){
        return hold("CROSS_RUNNER_PERSISTENT_CHALLENGE_REPLAY");
    }
    let sequence=match seq.checked_add(1){
        Some(v)=>v,None=>return hold("CROSS_RUNNER_SEQUENCE_OVERFLOW"),
    };
    let mut r=Receipt{schema:JOURNAL_SCHEMA.into(),sequence,previous_sha256:head,
        challenge_a:nonce_a.clone(),challenge_b:nonce_b.clone(),
        enrollment_sha256:enrollment_sha,highwater_sha256:highwater_sha,
        receipt_sha256:String::new()};
    r.receipt_sha256=match receipt_hash(&r){Ok(v)=>v,Err(e)=>return hold(e)};
    let mut data=match serde_json::to_vec(&r){Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED")};
    data.push(b'\n');
    let mut file=match OpenOptions::new().append(true).create(true).open(local_journal) {
        Ok(v)=>v,Err(_)=>return hold("CROSS_RUNNER_LEDGER_OPEN_FAILED"),
    };
    if file.write_all(&data).is_err()||file.sync_all().is_err(){
        return hold("CROSS_RUNNER_LEDGER_WRITE_FAILED");
    }
    match inspect(local_journal){
        Ok((count,tip,_)) if count==sequence&&tip==r.receipt_sha256=>
            Verdict{documentary_consistent:true,consumed:true,reasons:vec![],
                receipt_sha256:Some(tip),independent_custody:false,
                operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false},
        _=>hold("CROSS_RUNNER_LEDGER_READBACK_FAILED"),
    }
}
