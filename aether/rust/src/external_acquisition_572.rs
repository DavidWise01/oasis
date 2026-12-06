//! AETHER-572: file-based checkpoint acquisition and cross-session replay ledger.
//! Local journaling is NOT an independently held or rollback-proof custody checkpoint.
use crate::external_checkpoint_571::{self, Expectation, SignedCheckpoint};
use crate::sha256_hex;
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

pub const SCHEMA: &str = "AETHER-572/local-acquisition-receipt-v1";
pub const GENESIS: &str = "AETHER-572/GENESIS";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema: String,
    pub sequence: u64,
    pub predecessor_sha256: String,
    pub checkpoint_sha256: String,
    pub challenge_nonce: String,
    pub artifact_sha256: String,
    pub receipt_sha256: String,
}

#[derive(Debug)]
pub struct InputFiles<'a> {
    pub signed_checkpoint: &'a Path,
    pub archive: &'a Path,
    pub report: &'a Path,
    pub manifest: &'a Path,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Outcome {
    pub documentary_consistent: bool,
    pub appended: bool,
    pub reasons: Vec<String>,
    pub receipt_sha256: Option<String>,
    pub independent_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}

fn reject(reason: String) -> Outcome {
    Outcome { documentary_consistent: false, appended: false, reasons: vec![reason],
        receipt_sha256: None, independent_custody: false,
        operational_authority: "HOLD".into(), physical_act_allowed: false, may_recover: false }
}

fn digest(r: &Receipt) -> Result<String, String> {
    let parts = (&r.schema, r.sequence, &r.predecessor_sha256,
        &r.checkpoint_sha256, &r.challenge_nonce, &r.artifact_sha256);
    serde_json::to_vec(&parts).map(|b| sha256_hex(&b)).map_err(|_| "RECEIPT_SERIALIZATION_ERROR".into())
}

/// Inspect all entries, rejecting torn tails, modified hashes and repeated nonces.
/// An empty ledger is genesis, not a historical-proof certificate.
pub fn inspect(ledger: &Path) -> Result<(u64, String, HashSet<String>, HashSet<String>), String> {
    let bytes = match fs::read(ledger) {
        Ok(b) => b,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Vec::new(),
        Err(_) => return Err("LEDGER_READ_FAILURE".into()),
    };
    if !bytes.is_empty() && bytes.last() != Some(&b'\n') {
        return Err("TORN_RECEIPT_TAIL".into());
    }
    let mut previous = GENESIS.to_string();
    let mut nonces = HashSet::new();
    let mut checkpoints = HashSet::new();
    let mut count = 0u64;
    for line in bytes.split(|b| *b == b'\n').filter(|l| !l.is_empty()) {
        let r: Receipt = serde_json::from_slice(line).map_err(|_| "INVALID_RECEIPT_JSON")?;
        count = count.checked_add(1).ok_or("RECEIPT_SEQUENCE_OVERFLOW")?;
        if r.schema != SCHEMA || r.sequence != count || r.predecessor_sha256 != previous
            || digest(&r)? != r.receipt_sha256 {
            return Err("RECEIPT_CHAIN_CORRUPTION".into());
        }
        if r.challenge_nonce.is_empty() || !nonces.insert(r.challenge_nonce)
            || !checkpoints.insert(r.checkpoint_sha256) {
            return Err("RECEIPT_REPLAY_IN_HISTORY".into());
        }
        previous = r.receipt_sha256;
    }
    Ok((count, previous, nonces, checkpoints))
}

struct Lock(PathBuf);
impl Drop for Lock {
    fn drop(&mut self) { let _ = fs::remove_file(&self.0); }
}

/// Fail-closed documentary acquisition from exact local files. Caller-provided
/// trust anchors are not evidence of external administration. Lock ownership,
/// ledger rollback and independent witness custody are NOT certified.
pub fn acquire(files: &InputFiles<'_>, expected: &Expectation, ledger: &Path) -> Outcome {
    let lock_path = ledger.with_extension("aether572.lock");
    let mut lock = match OpenOptions::new().write(true).create_new(true).open(&lock_path) {
        Ok(f) => f,
        Err(_) => return reject("LEDGER_LOCK_UNAVAILABLE".into()),
    };
    if lock.write_all(b"AETHER-572-LOCAL-LOCK\n").is_err() || lock.sync_all().is_err() {
        // Lock remains, fail closed; do not claim safe recovery.
        return reject("LEDGER_LOCK_WRITE_FAILURE".into());
    }
    let _guard = Lock(lock_path);
    let read = |p: &Path| fs::read(p).map_err(|_| "ACQUISITION_BYTES_UNAVAILABLE".to_string());
    let signed_bytes = match read(files.signed_checkpoint) { Ok(v) => v, Err(e) => return reject(e) };
    let signed: SignedCheckpoint = match serde_json::from_slice(&signed_bytes) {
        Ok(s) => s, Err(_) => return reject("INVALID_SIGNED_CHECKPOINT".into())
    };
    let archive = match read(files.archive) { Ok(v) => v, Err(e) => return reject(e) };
    let report = match read(files.report) { Ok(v) => v, Err(e) => return reject(e) };
    let manifest = match read(files.manifest) { Ok(v) => v, Err(e) => return reject(e) };
    let assessment = external_checkpoint_571::assess(&signed, expected, &archive, &report, &manifest);
    if !assessment.documentary_consistent {
        return Outcome { documentary_consistent: false, appended: false, reasons: assessment.reasons,
            receipt_sha256: None, independent_custody: false,
            operational_authority: "HOLD".into(), physical_act_allowed: false, may_recover: false };
    }
    let (count, predecessor, nonces, checkpoints) = match inspect(ledger) {
        Ok(v) => v, Err(e) => return reject(e)
    };
    let checkpoint_sha256 = match external_checkpoint_571::checkpoint_hash(&signed.record) {
        Ok(v) => v, Err(_) => return reject("CHECKPOINT_HASH_FAILURE".into())
    };
    if nonces.contains(&signed.record.challenge_nonce) || checkpoints.contains(&checkpoint_sha256) {
        return reject("PERSISTENT_CHALLENGE_OR_CHECKPOINT_REPLAY".into());
    }
    let sequence = match count.checked_add(1) {
        Some(v) => v, None => return reject("RECEIPT_SEQUENCE_OVERFLOW".into())
    };
    let mut receipt = Receipt { schema: SCHEMA.into(), sequence, predecessor_sha256: predecessor,
        checkpoint_sha256, challenge_nonce: signed.record.challenge_nonce.clone(),
        artifact_sha256: sha256_hex(&archive), receipt_sha256: String::new() };
    receipt.receipt_sha256 = match digest(&receipt) { Ok(v) => v, Err(e) => return reject(e) };
    let mut output = match OpenOptions::new().create(true).append(true).open(ledger) {
        Ok(f) => f, Err(_) => return reject("LEDGER_OPEN_FAILURE".into())
    };
    let mut serialized = match serde_json::to_vec(&receipt) {
        Ok(v) => v, Err(_) => return reject("RECEIPT_SERIALIZATION_ERROR".into())
    };
    serialized.push(b'\n');
    if output.write_all(&serialized).is_err() || output.sync_all().is_err() {
        return reject("LEDGER_WRITE_FAILURE".into());
    }
    let receipt_hash = receipt.receipt_sha256.clone();
    match inspect(ledger) {
        Ok((n, h, _, _)) if n == sequence && h == receipt_hash => Outcome {
            documentary_consistent: true, appended: true, reasons: Vec::new(),
            receipt_sha256: Some(receipt_hash),
            independent_custody: false, operational_authority: "HOLD".into(),
            physical_act_allowed: false, may_recover: false
        },
        _ => reject("LEDGER_READBACK_FAILURE".into()),
    }
}
