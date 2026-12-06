//! AETHER-599: persistent local one-use frozen succession acquisition.
 //! The historical journal and its expected head are caller-held; validation
 //! establishes documentary consistency, NOT independent external custody.
use crate::{
    frozen_succession_readback_598::{self, Policy as EnrollmentPolicy, SignedEnrollment},
    succession_highwater_597::Policy as HighwaterPolicy,
    sha256_hex,
};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashSet,
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};
pub const SCHEMA: &str = "AETHER-599/frozen-succession-acquisition-v1";
pub const GENESIS: &str = "AETHER-599/GENESIS";
pub const MAX_JOURNAL_BYTES: u64 = 1_048_576;
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema: String,
    pub sequence: u64,
    pub previous_sha256: String,
    pub acquisition_challenge: String,
    pub signed_enrollment_sha256: String,
    pub enrollment_record_sha256: String,
    pub acquired_highwater_sha256: String,
    pub witness_checkpoint_sha256: String,
    pub receipt_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub consumed: bool,
    pub reasons: Vec<String>,
    pub retained_local_head: Option<String>,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hold(reason: impl Into<String>) -> Verdict {
    Verdict {
        documentary_consistent: false, consumed: false,
        reasons: vec![reason.into()], retained_local_head: None,
        independently_authenticated_custody: false,
        operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
fn receipt_hash(r: &Receipt) -> Result<String, String> {
    serde_json::to_vec(&(
        &r.schema, r.sequence, &r.previous_sha256, &r.acquisition_challenge,
        &r.signed_enrollment_sha256, &r.enrollment_record_sha256,
        &r.acquired_highwater_sha256, &r.witness_checkpoint_sha256,
    )).map(|raw| sha256_hex(&raw)).map_err(|_| "RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect(path: &Path) -> Result<(u64, String, HashSet<String>, HashSet<String>), String> {
    let raw = match fs::read(path) {
        Ok(bytes) => bytes,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Vec::new(),
        Err(_) => return Err("ACQUISITION_JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64 > MAX_JOURNAL_BYTES {
        return Err("ACQUISITION_JOURNAL_CAPACITY_EXCEEDED".into());
    }
    if !raw.is_empty() && !raw.ends_with(b"\n") {
        return Err("ACQUISITION_JOURNAL_TORN_TAIL".into());
    }
    let mut count = 0u64;
    let mut head = GENESIS.to_string();
    let mut challenges = HashSet::new();
    let mut enrollments = HashSet::new();
    for line in raw.split(|b| *b == b'\n').filter(|line| !line.is_empty()) {
        let r: Receipt = serde_json::from_slice(line)
            .map_err(|_| "ACQUISITION_JOURNAL_INVALID_JSON")?;
        count = count.checked_add(1).ok_or("ACQUISITION_SEQUENCE_OVERFLOW")?;
        if r.schema != SCHEMA || r.sequence != count || r.previous_sha256 != head ||
            !valid_sha(&r.signed_enrollment_sha256) ||
            !valid_sha(&r.enrollment_record_sha256) ||
            !valid_sha(&r.acquired_highwater_sha256) ||
            !valid_sha(&r.witness_checkpoint_sha256) ||
            receipt_hash(&r)? != r.receipt_sha256 {
            return Err("ACQUISITION_JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.acquisition_challenge.is_empty() ||
            !challenges.insert(r.acquisition_challenge) ||
            !enrollments.insert(r.enrollment_record_sha256) {
            return Err("ACQUISITION_HISTORY_REPLAY".into());
        }
        head = r.receipt_sha256;
    }
    Ok((count, head, challenges, enrollments))
}
struct LocalLock(PathBuf);
impl Drop for LocalLock {
    fn drop(&mut self) { let _ = fs::remove_file(&self.0); }
}
/// Consumes a unique acquisition challenge and enrollment into a bounded,
/// locally durable journal. Does not establish independent transport provenance.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    history_596: &Path,
    highwater_a: &Path, highwater_b: &Path,
    enrollment_a: &Path, enrollment_b: &Path,
    highwater_policy: &HighwaterPolicy,
    enrollment_policy: &EnrollmentPolicy,
    acquisition_challenge: &str,
    prior_consumed_challenges: &[String],
    journal: &Path,
    expected_prior_head: &str,
) -> Verdict {
    let lock_path = journal.with_extension("aether599.lock");
    let _lock = match OpenOptions::new().create_new(true).write(true).open(&lock_path) {
        Ok(file) => file, Err(_) => return hold("ACQUISITION_LOCK_UNAVAILABLE"),
    };
    let _guard = LocalLock(lock_path);
    let qualified = frozen_succession_readback_598::assess(
        history_596, highwater_a, highwater_b, enrollment_a, enrollment_b,
        highwater_policy, enrollment_policy,
    );
    if !qualified.documentary_consistent || qualified.independently_authenticated_custody ||
        qualified.external_historical_retention_proven ||
        qualified.operational_authority != "HOLD" {
        return hold(format!("FROZEN_598_FAILED:{}", qualified.reasons.join(",")));
    }
    if acquisition_challenge.is_empty() ||
        acquisition_challenge == enrollment_policy.expected_nonce ||
        acquisition_challenge == highwater_policy.expected_checkpoint_nonce ||
        prior_consumed_challenges.iter().any(|n| n == acquisition_challenge) {
        return hold("ACQUISITION_CHALLENGE_REPLAY_OR_COLLISION");
    }
    let enrollment_raw = match fs::read(enrollment_a) {
        Ok(bytes) => bytes, Err(_) => return hold("ENROLLMENT_READBACK_FAILED"),
    };
    let signed: SignedEnrollment = match serde_json::from_slice(&enrollment_raw) {
        Ok(v) => v, Err(_) => return hold("ENROLLMENT_READBACK_INVALID"),
    };
    let enrollment_sha = match frozen_succession_readback_598::enrollment_hash(&signed.record) {
        Ok(hash) => hash, Err(_) => return hold("ENROLLMENT_HASH_FAILED"),
    };
    let (count, head, challenges, enrollments) = match inspect(journal) {
        Ok(v) => v, Err(e) => return hold(e),
    };
    if expected_prior_head != head { return hold("ACQUISITION_PRIOR_HEAD_MISMATCH"); }
    if challenges.contains(acquisition_challenge) || enrollments.contains(&enrollment_sha) {
        return hold("PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    let sequence = match count.checked_add(1) {
        Some(v) => v, None => return hold("ACQUISITION_SEQUENCE_OVERFLOW"),
    };
    let mut receipt = Receipt {
        schema: SCHEMA.into(), sequence, previous_sha256: head,
        acquisition_challenge: acquisition_challenge.into(),
        signed_enrollment_sha256: sha256_hex(&enrollment_raw),
        enrollment_record_sha256: enrollment_sha,
        acquired_highwater_sha256: enrollment_policy.pinned_highwater_bytes_sha256.clone(),
        witness_checkpoint_sha256: highwater_policy.pinned_highwater_sha256.clone(),
        receipt_sha256: String::new(),
    };
    receipt.receipt_sha256 = match receipt_hash(&receipt) {
        Ok(v) => v, Err(e) => return hold(e),
    };
    let mut encoded = match serde_json::to_vec(&receipt) {
        Ok(v) => v, Err(_) => return hold("RECEIPT_ENCODING_FAILED"),
    };
    encoded.push(b'\n');
    let current_size = match fs::metadata(journal) {
        Ok(m) => m.len(),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => 0,
        Err(_) => return hold("ACQUISITION_JOURNAL_METADATA_FAILED"),
    };
    if current_size.checked_add(encoded.len() as u64)
        .is_none_or(|n| n > MAX_JOURNAL_BYTES) {
        return hold("ACQUISITION_JOURNAL_CAPACITY_EXCEEDED");
    }
    let mut output = match OpenOptions::new().create(true).append(true).open(journal) {
        Ok(file) => file, Err(_) => return hold("ACQUISITION_JOURNAL_OPEN_FAILED"),
    };
    if output.write_all(&encoded).is_err() || output.sync_all().is_err() {
        return hold("ACQUISITION_JOURNAL_WRITE_FAILED");
    }
    match inspect(journal) {
        Ok((n, tip, _, _)) if n == sequence && tip == receipt.receipt_sha256 =>
            Verdict {
                documentary_consistent: true, consumed: true, reasons: vec![],
                retained_local_head: Some(tip),
                independently_authenticated_custody: false,
                operational_authority: "HOLD".into(),
                physical_act_allowed: false, may_recover: false,
            },
        _ => hold("ACQUISITION_JOURNAL_READBACK_FAILED"),
    }
}
