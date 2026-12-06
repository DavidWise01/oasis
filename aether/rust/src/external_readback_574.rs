//! AETHER-574: pinned witness-file readback and durable local nonce consumption.
//! A local file and caller-supplied pin do NOT demonstrate independent external custody.
//! Reconstructing the receipt journal or its caller-controlled pin can defeat rollback detection.
use crate::external_succession_573::{self, Policy, SignedWitness};
use crate::sha256_hex;
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::Path;

pub const SCHEMA: &str = "AETHER-574/witness-consumption-v1";
pub const GENESIS: &str = "AETHER-574/GENESIS";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema: String,
    pub sequence: u64,
    pub previous_sha256: String,
    pub witness_bytes_sha256: String,
    pub witness_sha256: String,
    pub challenge_nonce: String,
    pub receipt_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Assessment {
    pub documentary_consistent: bool,
    pub consumed: bool,
    pub reasons: Vec<String>,
    pub receipt_sha256: Option<String>,
    pub independent_historical_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hold(reason: &str) -> Assessment {
    Assessment { documentary_consistent: false, consumed: false,
        reasons: vec![reason.into()], receipt_sha256: None,
        independent_historical_custody: false, operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false }
}
fn receipt_hash(r: &Receipt) -> Result<String, String> {
    serde_json::to_vec(&(&r.schema, r.sequence, &r.previous_sha256,
        &r.witness_bytes_sha256, &r.witness_sha256, &r.challenge_nonce))
        .map(|bytes| sha256_hex(&bytes)).map_err(|_| "RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect_receipts(path: &Path) -> Result<(u64, String, HashSet<String>, HashSet<String>), String> {
    let bytes = match fs::read(path) {
        Ok(v) => v,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Vec::new(),
        Err(_) => return Err("CONSUMPTION_LEDGER_READ_FAILED".into()),
    };
    if !bytes.is_empty() && bytes.last() != Some(&b'\n') {
        return Err("CONSUMPTION_TORN_TAIL".into());
    }
    let mut count = 0u64;
    let mut head = GENESIS.to_string();
    let mut nonces = HashSet::new();
    let mut witnesses = HashSet::new();
    for line in bytes.split(|b| *b == b'\n').filter(|b| !b.is_empty()) {
        let r: Receipt = serde_json::from_slice(line).map_err(|_| "INVALID_CONSUMPTION_JSON")?;
        count = count.checked_add(1).ok_or("CONSUMPTION_COUNT_OVERFLOW")?;
        if r.schema != SCHEMA || r.sequence != count || r.previous_sha256 != head
            || receipt_hash(&r)? != r.receipt_sha256 {
            return Err("CONSUMPTION_CHAIN_CORRUPT".into());
        }
        if r.challenge_nonce.is_empty() || !nonces.insert(r.challenge_nonce)
            || !witnesses.insert(r.witness_sha256) {
            return Err("CONSUMPTION_HISTORY_REPLAY".into());
        }
        head = r.receipt_sha256;
    }
    Ok((count, head, nonces, witnesses))
}
struct LocalLock(std::path::PathBuf);
impl Drop for LocalLock {
    fn drop(&mut self) { let _ = fs::remove_file(&self.0); }
}
/// Acquire a witness from previously obtained bytes in a file, compare a pinned
/// acquisition hash, verify AETHER-573 historical prefix, then consume a nonce
/// under a local single-writer lock. Network transport and independent administration
/// are NOT authenticated by this routine.
pub fn acquire_and_consume(
    historical_journal: &Path,
    witness_file: &Path,
    pinned_witness_file_sha256: &str,
    witness_policy: &Policy,
    consumption_journal: &Path,
) -> Assessment {
    let lock_path = consumption_journal.with_extension("aether574.lock");
    let _lock_handle = match OpenOptions::new().write(true).create_new(true).open(&lock_path) {
        Ok(v) => v,
        Err(_) => return hold("CONSUMPTION_LOCK_UNAVAILABLE"),
    };
    let _guard = LocalLock(lock_path);
    let raw = match fs::read(witness_file) {
        Ok(v) => v, Err(_) => return hold("WITNESS_FILE_UNAVAILABLE")
    };
    let actual_hash = sha256_hex(&raw);
    if pinned_witness_file_sha256.len() != 64
        || !pinned_witness_file_sha256.bytes().all(|c| c.is_ascii_hexdigit())
        || actual_hash != pinned_witness_file_sha256 {
        return hold("WITNESS_FILE_BYTES_MISMATCH");
    }
    let signed: SignedWitness = match serde_json::from_slice(&raw) {
        Ok(v) => v, Err(_) => return hold("WITNESS_FILE_INVALID_JSON")
    };
    let verdict = external_succession_573::assess(historical_journal, &signed, witness_policy);
    if !verdict.documentary_consistent {
        return Assessment { documentary_consistent: false, consumed: false,
            reasons: verdict.reasons, receipt_sha256: None,
            independent_historical_custody: false, operational_authority: "HOLD".into(),
            physical_act_allowed: false, may_recover: false };
    }
    let (count, previous, nonces, witnesses) = match inspect_receipts(consumption_journal) {
        Ok(v) => v, Err(e) => return hold(&e)
    };
    let witness_hash = match external_succession_573::witness_hash(&signed.witness) {
        Ok(v) => v, Err(_) => return hold("WITNESS_HASH_ERROR")
    };
    if nonces.contains(&signed.witness.challenge_nonce) || witnesses.contains(&witness_hash) {
        return hold("PERSISTENT_WITNESS_REPLAY");
    }
    let next = match count.checked_add(1) {
        Some(v) => v, None => return hold("CONSUMPTION_COUNT_OVERFLOW")
    };
    let mut receipt = Receipt { schema: SCHEMA.into(), sequence: next,
        previous_sha256: previous, witness_bytes_sha256: actual_hash,
        witness_sha256: witness_hash, challenge_nonce: signed.witness.challenge_nonce,
        receipt_sha256: String::new() };
    receipt.receipt_sha256 = match receipt_hash(&receipt) {
        Ok(v) => v, Err(e) => return hold(&e)
    };
    let mut bytes = match serde_json::to_vec(&receipt) {
        Ok(v) => v, Err(_) => return hold("RECEIPT_ENCODING_FAILED")
    };
    bytes.push(b'\n');
    let mut output = match OpenOptions::new().append(true).create(true).open(consumption_journal) {
        Ok(v) => v, Err(_) => return hold("CONSUMPTION_LEDGER_OPEN_FAILED")
    };
    if output.write_all(&bytes).is_err() || output.sync_all().is_err() {
        return hold("CONSUMPTION_LEDGER_WRITE_FAILED");
    }
    match inspect_receipts(consumption_journal) {
        Ok((observed, head, _, _)) if observed == next && head == receipt.receipt_sha256 => Assessment {
            documentary_consistent: true, consumed: true, reasons: vec![],
            receipt_sha256: Some(head), independent_historical_custody: false,
            operational_authority: "HOLD".into(), physical_act_allowed: false, may_recover: false
        },
        _ => hold("CONSUMPTION_READBACK_FAILED"),
    }
}
