//! AETHER-584: signed runner enrollment and replay-resistant local consumption.
//! This validates caller-supplied enrollment keys and two 583 readbacks.
//! The journal and authority pins are NOT independently retained or rollback-proof.
//! Neither documentary success nor a valid signature grants operational authority.
use crate::{sha256_hex, verifying_key, PublicJwk};
use crate::cross_runner_583::{self, Expectation, Input};
use p256::ecdsa::{signature::Verifier, Signature};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

pub const SCHEMA: &str = "AETHER-584/runner-consumption-v1";
pub const ENROLLMENT_SCHEMA: &str = "AETHER-584/signed-runner-enrollment-v1";
pub const GENESIS: &str = "AETHER-584/GENESIS";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Enrollment {
    pub schema: String,
    pub runner_id: String,
    pub runner_key_sha256: String,
    pub signing_authority_id: String,
    pub declared_control_root: String,
    pub enrollment_nonce: String,
    pub enrollment_epoch: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SignedEnrollment {
    pub record: Enrollment,
    pub signature_hex: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct EnrollmentPin {
    pub signing_authority_id: String,
    pub authority_key: PublicJwk,
    pub authority_key_sha256: String,
    pub enrolled_record_sha256: String,
    pub expected_enrollment_nonce: String,
    pub expected_epoch: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema: String,
    pub sequence: u64,
    pub previous_sha256: String,
    pub runner_a_challenge: String,
    pub runner_b_challenge: String,
    pub runner_a_enrollment_sha256: String,
    pub runner_b_enrollment_sha256: String,
    pub highwater_sha256: String,
    pub receipt_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub consumed: bool,
    pub reasons: Vec<String>,
    pub receipt_sha256: Option<String>,
    pub independent_historical_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hold(reason: impl Into<String>) -> Verdict {
    Verdict {documentary_consistent:false,consumed:false,reasons:vec![reason.into()],
        receipt_sha256:None,independent_historical_custody:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false}
}
fn digest(r:&Receipt)->Result<String,String>{
    serde_json::to_vec(&(&r.schema,r.sequence,&r.previous_sha256,
        &r.runner_a_challenge,&r.runner_b_challenge,&r.runner_a_enrollment_sha256,
        &r.runner_b_enrollment_sha256,&r.highwater_sha256))
        .map(|b|sha256_hex(&b)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub fn enrollment_hash(e:&Enrollment)->Result<String,serde_json::Error>{
    serde_json::to_vec(e).map(|b|sha256_hex(&b))
}
fn verify_enrollment(s:&SignedEnrollment,p:&EnrollmentPin,i:&Input<'_>)->Result<String,String>{
    let r=&s.record;
    if r.schema!=ENROLLMENT_SCHEMA || r.runner_id!=i.signed_runner.record.runner_id
        || r.runner_id!=i.runner_policy.expected_runner_id
        || r.declared_control_root!=i.signed_runner.record.control_root
        || r.declared_control_root.is_empty()
        || r.signing_authority_id!=p.signing_authority_id
        || r.enrollment_nonce.is_empty() || r.enrollment_nonce!=p.expected_enrollment_nonce
        || r.enrollment_epoch==0 || r.enrollment_epoch!=p.expected_epoch {
        return Err("ENROLLMENT_IDENTITY_OR_EPOCH_MISMATCH".into());
    }
    let runner_key=serde_json::to_vec(&i.runner_policy.key)
        .map(|v|sha256_hex(&v)).map_err(|_|"RUNNER_KEY_ENCODING_FAILED")?;
    if r.runner_key_sha256!=runner_key ||
        r.runner_key_sha256!=i.runner_policy.pinned_key_sha256 {
        return Err("ENROLLED_RUNNER_KEY_MISMATCH".into());
    }
    let current=enrollment_hash(r).map_err(|_|"ENROLLMENT_HASH_FAILED")?;
    if current!=p.enrolled_record_sha256 {
        return Err("ENROLLMENT_RECORD_PIN_MISMATCH".into());
    }
    let authority_hash=serde_json::to_vec(&p.authority_key)
        .map(|v|sha256_hex(&v)).map_err(|_|"AUTHORITY_KEY_ENCODING_FAILED")?;
    if authority_hash!=p.authority_key_sha256 || authority_hash==runner_key {
        return Err("ENROLLMENT_AUTHORITY_KEY_PIN_FAILED".into());
    }
    let signature=hex::decode(&s.signature_hex).ok()
        .and_then(|raw|Signature::from_slice(&raw).ok());
    match (verifying_key(&p.authority_key),serde_json::to_vec(r),signature) {
        (Ok(key),Ok(raw),Some(sig)) if key.verify(&raw,&sig).is_ok()=>Ok(current),
        _=>Err("ENROLLMENT_SIGNATURE_INVALID".into()),
    }
}
pub fn inspect(path:&Path)->Result<(u64,String,HashSet<String>,HashSet<String>),String>{
    let raw=match fs::read(path){
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("RECEIPT_LEDGER_READ_FAILED".into()),
    };
    if !raw.is_empty() && !raw.ends_with(b"\n"){
        return Err("RECEIPT_LEDGER_TORN_TAIL".into());
    }
    let mut count=0u64;
    let mut head=GENESIS.to_string();
    let mut challenges=HashSet::new();
    let mut enrollments=HashSet::new();
    for line in raw.split(|c|*c==b'\n').filter(|line|!line.is_empty()){
        let r:Receipt=serde_json::from_slice(line).map_err(|_|"RECEIPT_INVALID_JSON")?;
        count=count.checked_add(1).ok_or("RECEIPT_SEQUENCE_OVERFLOW")?;
        if r.schema!=SCHEMA || r.sequence!=count || r.previous_sha256!=head
            || digest(&r)?!=r.receipt_sha256 {
            return Err("RECEIPT_CHAIN_CORRUPTION".into());
        }
        if r.runner_a_challenge.is_empty() || r.runner_b_challenge.is_empty()
            || r.runner_a_challenge==r.runner_b_challenge
            || !challenges.insert(r.runner_a_challenge)
            || !challenges.insert(r.runner_b_challenge)
            || !enrollments.insert(r.runner_a_enrollment_sha256)
            || !enrollments.insert(r.runner_b_enrollment_sha256) {
            return Err("RECEIPT_HISTORY_REPLAY".into());
        }
        head=r.receipt_sha256;
    }
    Ok((count,head,challenges,enrollments))
}
struct LocalLock(PathBuf);
impl Drop for LocalLock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
/// Fail closed on enrollment/key mismatch, signed runner failure, history
/// corruption, repeat challenges and caller-provided prior-head mismatch.
/// OS-local locks and fsync do not establish independently administered retention.
pub fn consume(
    a:&Input<'_>,b:&Input<'_>,expected:&Expectation,
    enrollment_a:&SignedEnrollment,enrollment_b:&SignedEnrollment,
    pin_a:&EnrollmentPin,pin_b:&EnrollmentPin,
    ledger:&Path,expected_prior_head:&str,
)->Verdict{
    let lock_path=ledger.with_extension("aether584.lock");
    let _lock=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(v)=>v,Err(_)=>return hold("CONSUMPTION_LOCK_UNAVAILABLE"),
    };
    let _guard=LocalLock(lock_path);
    let hash_a=match verify_enrollment(enrollment_a,pin_a,a){
        Ok(v)=>v,Err(e)=>return hold(format!("A:{e}")),
    };
    let hash_b=match verify_enrollment(enrollment_b,pin_b,b){
        Ok(v)=>v,Err(e)=>return hold(format!("B:{e}")),
    };
    if pin_a.authority_key_sha256==pin_b.authority_key_sha256
        || pin_a.signing_authority_id==pin_b.signing_authority_id
        || enrollment_a.record.enrollment_nonce==enrollment_b.record.enrollment_nonce
        || hash_a==hash_b {
        return hold("DECLARED_ENROLLMENT_AUTHORITY_OR_NONCE_COLLISION");
    }
    let qualification=cross_runner_583::assess(a,b,expected);
    if !qualification.documentary_consistent ||
        qualification.independently_authenticated_custody ||
        qualification.operational_authority!="HOLD" {
        return hold(format!("CROSS_RUNNER_QUALIFICATION_FAILED:{}",
            qualification.reasons.join(",")));
    }
    let (count,head,challenges,enrollments)=match inspect(ledger){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    if expected_prior_head!=head {return hold("PRIOR_HEAD_PIN_MISMATCH");}
    let nonce_a=&a.signed_runner.record.challenge_nonce;
    let nonce_b=&b.signed_runner.record.challenge_nonce;
    if challenges.contains(nonce_a)||challenges.contains(nonce_b)
        || enrollments.contains(&hash_a)||enrollments.contains(&hash_b) {
        return hold("PERSISTENT_RUNNER_OR_ENROLLMENT_REPLAY");
    }
    let sequence=match count.checked_add(1){
        Some(v)=>v,None=>return hold("RECEIPT_SEQUENCE_OVERFLOW"),
    };
    let mut receipt=Receipt {
        schema:SCHEMA.into(),sequence,previous_sha256:head,
        runner_a_challenge:nonce_a.clone(),runner_b_challenge:nonce_b.clone(),
        runner_a_enrollment_sha256:hash_a,runner_b_enrollment_sha256:hash_b,
        highwater_sha256:expected.expected_highwater_sha256.clone(),
        receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match digest(&receipt){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    let mut raw=match serde_json::to_vec(&receipt){
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    raw.push(b'\n');
    let mut out=match OpenOptions::new().append(true).create(true).open(ledger){
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_LEDGER_OPEN_FAILED"),
    };
    if out.write_all(&raw).is_err()||out.sync_all().is_err(){
        return hold("RECEIPT_LEDGER_WRITE_FAILED");
    }
    match inspect(ledger){
        Ok((observed,tip,_,_)) if observed==sequence && tip==receipt.receipt_sha256=>
            Verdict{documentary_consistent:true,consumed:true,reasons:vec![],
                receipt_sha256:Some(tip),independent_historical_custody:false,
                operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false},
        _=>hold("RECEIPT_LEDGER_READBACK_FAILED"),
    }
}
