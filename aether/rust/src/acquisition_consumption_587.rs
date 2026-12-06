//! AETHER-587: persistent local acquisition-challenge consumption.
//! The AETHER-586 signature and historical-prefix gate precedes any append.
//! No caller-controlled prior-head pin or local fsync proves external custody.
use crate::{runner_acquisition_586::{self, Acquisition, PinnedAcquisition},
    runner_highwater_585::Policy as HighwaterPolicy, sha256_hex};
use serde::{Deserialize, Serialize};
use std::{collections::HashSet,fs::{self, OpenOptions},io::Write,path::{Path,PathBuf}};

pub const SCHEMA:&str="AETHER-587/acquisition-consumption-v1";
pub const GENESIS:&str="AETHER-587/GENESIS";
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Receipt {
    pub schema:String,
    pub sequence:u64,
    pub previous_sha256:String,
    pub acquisition_challenge:String,
    pub acquisition_report_sha256:String,
    pub acquired_highwater_sha256:String,
    pub source_run_id:u64,
    pub receipt_sha256:String,
}
#[derive(Clone,Debug,Serialize,Deserialize)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub consumed:bool,
    pub reasons:Vec<String>,
    pub retained_head_sha256:Option<String>,
    pub independently_authenticated_custody:bool,
    pub operational_authority:String,
    pub physical_act_allowed:bool,
    pub may_recover:bool,
}
fn hold(reason:impl Into<String>)->Verdict {
    Verdict{documentary_consistent:false,consumed:false,reasons:vec![reason.into()],
        retained_head_sha256:None,independently_authenticated_custody:false,
        operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false}
}
fn receipt_hash(r:&Receipt)->Result<String,String> {
    serde_json::to_vec(&(&r.schema,r.sequence,&r.previous_sha256,
        &r.acquisition_challenge,&r.acquisition_report_sha256,
        &r.acquired_highwater_sha256,r.source_run_id))
        .map(|bytes|sha256_hex(&bytes)).map_err(|_|"RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect(path:&Path)->Result<(u64,String,HashSet<String>,HashSet<String>),String>{
    let raw=match fs::read(path) {
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("CONSUMPTION_READ_FAILED".into()),
    };
    if !raw.is_empty()&&!raw.ends_with(b"\n") {
        return Err("CONSUMPTION_TORN_TAIL".into());
    }
    let mut count=0u64;
    let mut tip=GENESIS.to_string();
    let mut challenges=HashSet::new();
    let mut reports=HashSet::new();
    for line in raw.split(|x|*x==b'\n').filter(|line|!line.is_empty()) {
        let receipt:Receipt=serde_json::from_slice(line)
            .map_err(|_|"CONSUMPTION_INVALID_JSON")?;
        count=count.checked_add(1).ok_or("CONSUMPTION_SEQUENCE_OVERFLOW")?;
        if receipt.schema!=SCHEMA || receipt.sequence!=count
            || receipt.previous_sha256!=tip || receipt.source_run_id==0
            || receipt_hash(&receipt)?!=receipt.receipt_sha256 {
            return Err("CONSUMPTION_CHAIN_CORRUPTION".into());
        }
        if receipt.acquisition_challenge.is_empty()
            || !challenges.insert(receipt.acquisition_challenge)
            || !reports.insert(receipt.acquisition_report_sha256) {
            return Err("CONSUMPTION_HISTORY_REPLAY".into());
        }
        tip=receipt.receipt_sha256;
    }
    Ok((count,tip,challenges,reports))
}
struct LocalLock(PathBuf);
impl Drop for LocalLock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
/// The report and challenge are documentary, not trusted transport attestations.
/// Caller-held expected_prior_head is not an external anti-rollback highwater.
pub fn consume(
    historical_journal:&Path,
    acquired_highwater:&Path,
    acquisition_report:&Path,
    pin:&PinnedAcquisition,
    highwater_policy:&HighwaterPolicy,
    consumption_ledger:&Path,
    expected_prior_head:&str,
)->Verdict {
    let lock_path=consumption_ledger.with_extension("aether587.lock");
    let _file=match OpenOptions::new().create_new(true).write(true).open(&lock_path) {
        Ok(v)=>v,Err(_)=>return hold("CONSUMPTION_LOCK_UNAVAILABLE"),
    };
    let _guard=LocalLock(lock_path);
    let check=runner_acquisition_586::assess(
        historical_journal,acquired_highwater,acquisition_report,pin,highwater_policy);
    if !check.documentary_consistent || !check.signed_highwater_verified
        || check.independently_authenticated_custody || check.operational_authority!="HOLD" {
        return hold(format!("ACQUISITION_586_FAILED:{}",check.reasons.join(",")));
    }
    let report_raw=match fs::read(acquisition_report) {
        Ok(v)=>v,Err(_)=>return hold("ACQUISITION_REPORT_READBACK_FAILED"),
    };
    let report:Acquisition=match serde_json::from_slice(&report_raw) {
        Ok(v)=>v,Err(_)=>return hold("ACQUISITION_REPORT_INVALID_JSON"),
    };
    let (count,tip,challenges,reports)=match inspect(consumption_ledger) {
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    if expected_prior_head!=tip {return hold("PRIOR_HEAD_PIN_MISMATCH");}
    let report_digest=sha256_hex(&report_raw);
    if challenges.contains(&report.challenge_nonce)||reports.contains(&report_digest) {
        return hold("PERSISTENT_ACQUISITION_CHALLENGE_REPLAY");
    }
    let seq=match count.checked_add(1) {
        Some(v)=>v,None=>return hold("CONSUMPTION_SEQUENCE_OVERFLOW"),
    };
    let mut receipt=Receipt {
        schema:SCHEMA.into(),sequence:seq,previous_sha256:tip,
        acquisition_challenge:report.challenge_nonce,
        acquisition_report_sha256:report_digest,
        acquired_highwater_sha256:pin.expected_readback_sha256.clone(),
        source_run_id:report.acquisition_run_id,receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match receipt_hash(&receipt) {
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    let mut bytes=match serde_json::to_vec(&receipt) {
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    bytes.push(b'\n');
    let mut output=match OpenOptions::new().create(true).append(true).open(consumption_ledger){
        Ok(v)=>v,Err(_)=>return hold("CONSUMPTION_OPEN_FAILED"),
    };
    if output.write_all(&bytes).is_err()||output.sync_all().is_err() {
        return hold("CONSUMPTION_WRITE_FAILED");
    }
    match inspect(consumption_ledger) {
        Ok((n,observed_tip,_,_)) if n==seq&&observed_tip==receipt.receipt_sha256=>
            Verdict{documentary_consistent:true,consumed:true,reasons:vec![],
                retained_head_sha256:Some(observed_tip),
                independently_authenticated_custody:false,
                operational_authority:"HOLD".into(),physical_act_allowed:false,may_recover:false},
        _=>hold("CONSUMPTION_READBACK_FAILED"),
    }
}
