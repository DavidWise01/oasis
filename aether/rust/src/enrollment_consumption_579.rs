//! AETHER-579: durable local enrollment-consumption history with a pinned prior head.
//! A caller-supplied head pin cannot prove independent historical retention.
//! Even a consistent signed enrollment MUST leave external custody and authority HOLD.
use crate::external_enrollment_578::{self, EnrollmentPolicy, SignedEnrollment};
use crate::external_succession_573::{Policy as WitnessPolicy, SignedWitness};
use crate::sha256_hex;
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

pub const SCHEMA: &str = "AETHER-579/enrollment-consumption-v1";
pub const GENESIS: &str = "AETHER-579/GENESIS";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema: String,
    pub sequence: u64,
    pub preceding_receipt_sha256: String,
    pub enrollment_sha256: String,
    pub witness_sha256: String,
    pub enrollment_nonce: String,
    pub receipt_sha256: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub appended: bool,
    pub reasons: Vec<String>,
    pub retained_head_sha256: Option<String>,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hold(why: impl Into<String>) -> Verdict {
    Verdict { documentary_consistent: false, appended: false,
        reasons: vec![why.into()], retained_head_sha256: None,
        independently_authenticated_custody: false, operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false }
}
fn digest(r: &Receipt) -> Result<String, String> {
    serde_json::to_vec(&(&r.schema,r.sequence,&r.preceding_receipt_sha256,
        &r.enrollment_sha256,&r.witness_sha256,&r.enrollment_nonce))
        .map(|raw| sha256_hex(&raw)).map_err(|_| "RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect(path: &Path) -> Result<(u64, String, HashSet<String>, HashSet<String>), String> {
    let raw = match fs::read(path) {
        Ok(bytes) => bytes,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Vec::new(),
        Err(_) => return Err("CONSUMPTION_READ_FAILED".into()),
    };
    if !raw.is_empty() && !raw.ends_with(b"\n") {
        return Err("CONSUMPTION_TORN_TAIL".into());
    }
    let mut count = 0u64;
    let mut predecessor = GENESIS.to_owned();
    let mut enrollment_hashes = HashSet::new();
    let mut nonces = HashSet::new();
    for line in raw.split(|b| *b == b'\n').filter(|s| !s.is_empty()) {
        let receipt: Receipt = serde_json::from_slice(line)
            .map_err(|_| "CONSUMPTION_INVALID_JSON")?;
        count = count.checked_add(1).ok_or("CONSUMPTION_OVERFLOW")?;
        if receipt.schema != SCHEMA || receipt.sequence != count
            || receipt.preceding_receipt_sha256 != predecessor
            || digest(&receipt)? != receipt.receipt_sha256 {
            return Err("CONSUMPTION_CHAIN_CORRUPTION".into());
        }
        if receipt.enrollment_nonce.is_empty()
            || !nonces.insert(receipt.enrollment_nonce)
            || !enrollment_hashes.insert(receipt.enrollment_sha256) {
            return Err("CONSUMPTION_HISTORY_REPLAY".into());
        }
        predecessor = receipt.receipt_sha256;
    }
    Ok((count,predecessor,nonces,enrollment_hashes))
}
struct LocalLock(PathBuf);
impl Drop for LocalLock {
    fn drop(&mut self) { let _ = fs::remove_file(&self.0); }
}
/// Acquire exact local bytes of enrollment and witness; verify the full AETHER-578
/// signature/ancestry gate, then consume once in an append-only local receipt chain.
/// A trusted remote monotonic head is NOT acquired. The caller's expected head
/// remains replaceable and does not certify remote independence or anti-rollback.
pub fn consume(
    source_journal: &Path,
    enrollment_file: &Path,
    witness_file: &Path,
    enrollment_policy: &EnrollmentPolicy,
    witness_policy: &WitnessPolicy,
    consumption_journal: &Path,
    expected_prior_head: &str,
) -> Verdict {
    let lock_path=consumption_journal.with_extension("aether579.lock");
    let _lock=match OpenOptions::new().create_new(true).write(true).open(&lock_path) {
        Ok(v)=>v,
        Err(_)=>return hold("CONSUMPTION_LOCK_UNAVAILABLE"),
    };
    let _guard=LocalLock(lock_path);
    let enrollment_bytes=match fs::read(enrollment_file) {
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_BYTES_UNAVAILABLE"),
    };
    let witness_bytes=match fs::read(witness_file) {
        Ok(v)=>v,Err(_)=>return hold("WITNESS_BYTES_UNAVAILABLE"),
    };
    let signed: SignedEnrollment=match serde_json::from_slice(&enrollment_bytes) {
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_INVALID_JSON"),
    };
    let witness: SignedWitness=match serde_json::from_slice(&witness_bytes) {
        Ok(v)=>v,Err(_)=>return hold("WITNESS_INVALID_JSON"),
    };
    let verified=external_enrollment_578::assess(
        source_journal,&witness,witness_policy,&signed,enrollment_policy);
    if !verified.documentary_consistent {
        return Verdict { documentary_consistent:false,appended:false,
            reasons:verified.reasons,retained_head_sha256:None,
            independently_authenticated_custody:false,operational_authority:"HOLD".into(),
            physical_act_allowed:false,may_recover:false };
    }
    let (count,head,nonces,enrollments)=match inspect(consumption_journal) {
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    if expected_prior_head != head { return hold("PRIOR_HEAD_PIN_MISMATCH"); }
    let enrollment_sha=sha256_hex(&enrollment_bytes);
    if nonces.contains(&signed.enrollment.challenge_nonce)
        || enrollments.contains(&enrollment_sha) {
        return hold("PERSISTENT_ENROLLMENT_REPLAY");
    }
    let sequence=match count.checked_add(1) {
        Some(v)=>v,None=>return hold("CONSUMPTION_OVERFLOW"),
    };
    let mut receipt=Receipt {
        schema:SCHEMA.into(),sequence,preceding_receipt_sha256:head,
        enrollment_sha256:enrollment_sha,witness_sha256:sha256_hex(&witness_bytes),
        enrollment_nonce:signed.enrollment.challenge_nonce,receipt_sha256:String::new(),
    };
    receipt.receipt_sha256=match digest(&receipt) {
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    let mut bytes=match serde_json::to_vec(&receipt) {
        Ok(v)=>v,Err(_)=>return hold("RECEIPT_ENCODING_FAILED"),
    };
    bytes.push(b'\n');
    let mut out=match OpenOptions::new().append(true).create(true).open(consumption_journal) {
        Ok(v)=>v,Err(_)=>return hold("CONSUMPTION_OPEN_FAILED"),
    };
    if out.write_all(&bytes).is_err() || out.sync_all().is_err() {
        return hold("CONSUMPTION_WRITE_FAILED");
    }
    match inspect(consumption_journal) {
        Ok((observed,tip,_,_)) if observed==sequence && tip==receipt.receipt_sha256 =>
            Verdict { documentary_consistent:true,appended:true,reasons:vec![],
                retained_head_sha256:Some(tip),
                independently_authenticated_custody:false,operational_authority:"HOLD".into(),
                physical_act_allowed:false,may_recover:false },
        _=>hold("CONSUMPTION_READBACK_FAILED"),
    }
}
