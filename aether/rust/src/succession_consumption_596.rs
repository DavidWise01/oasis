//! AETHER-596: bounded append-only consumption of frozen custodian succession.
//! The predecessor pin is caller supplied. This is local documentary consistency,
//! NOT independent external historical custody or operational finality.
use crate::{
    consumption_highwater_594::Policy as HighwaterPolicy,
    consumption_succession_595::{self, Policy as SuccessionPolicy, SignedSuccession},
    sha256_hex,
};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashSet,
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

pub const SCHEMA: &str = "AETHER-596/persistent-custodian-succession-v1";
pub const GENESIS: &str = "AETHER-596/GENESIS";
pub const MAX_JOURNAL_BYTES: u64 = 1_048_576;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Receipt {
    pub schema: String,
    pub sequence: u64,
    pub previous_sha256: String,
    pub challenge_nonce: String,
    pub signed_succession_sha256: String,
    pub succession_record_sha256: String,
    pub inherited_highwater_sha256: String,
    pub predecessor_succession_sha256: String,
    pub successor_key_sha256: String,
    pub successor_id: String,
    pub epoch: u64,
    pub receipt_sha256: String,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub consumed: bool,
    pub reasons: Vec<String>,
    pub local_head_sha256: Option<String>,
    pub independent_historical_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn hold(reason: impl Into<String>) -> Verdict {
    Verdict {
        documentary_consistent: false, consumed: false,
        reasons: vec![reason.into()], local_head_sha256: None,
        independent_historical_custody: false, operational_authority: "HOLD".into(),
        physical_act_allowed: false, may_recover: false,
    }
}
fn valid_sha(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|x| x.is_ascii_hexdigit()) && s == s.to_ascii_lowercase()
}
fn receipt_hash(r: &Receipt) -> Result<String, String> {
    serde_json::to_vec(&(
        &r.schema, r.sequence, &r.previous_sha256, &r.challenge_nonce,
        &r.signed_succession_sha256, &r.succession_record_sha256,
        &r.inherited_highwater_sha256, &r.predecessor_succession_sha256,
        &r.successor_key_sha256, &r.successor_id, r.epoch,
    )).map(|bytes| sha256_hex(&bytes))
        .map_err(|_| "RECEIPT_ENCODING_FAILED".into())
}
pub fn inspect(path: &Path) -> Result<(u64, String, HashSet<String>, HashSet<String>), String> {
    let raw = match fs::read(path) {
        Ok(bytes) => bytes,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Vec::new(),
        Err(_) => return Err("SUCCESSION_JOURNAL_READ_FAILED".into()),
    };
    if raw.len() as u64 > MAX_JOURNAL_BYTES {
        return Err("SUCCESSION_JOURNAL_CAPACITY_EXCEEDED".into());
    }
    if !raw.is_empty() && !raw.ends_with(b"\n") {
        return Err("SUCCESSION_JOURNAL_TORN_TAIL".into());
    }
    let mut seq = 0_u64;
    let mut head = GENESIS.to_string();
    let mut nonces = HashSet::new();
    let mut identities = HashSet::new();
    let mut records = HashSet::new();
    for line in raw.split(|b| *b == b'\n').filter(|line| !line.is_empty()) {
        let r: Receipt = serde_json::from_slice(line)
            .map_err(|_| "SUCCESSION_JOURNAL_INVALID_JSON")?;
        seq = seq.checked_add(1).ok_or("SUCCESSION_SEQUENCE_OVERFLOW")?;
        if r.schema != SCHEMA || r.sequence != seq || r.previous_sha256 != head ||
            r.epoch == 0 || r.successor_id.is_empty() ||
            !valid_sha(&r.signed_succession_sha256) ||
            !valid_sha(&r.succession_record_sha256) ||
            !valid_sha(&r.inherited_highwater_sha256) ||
            !valid_sha(&r.predecessor_succession_sha256) ||
            !valid_sha(&r.successor_key_sha256) ||
            receipt_hash(&r)? != r.receipt_sha256 {
            return Err("SUCCESSION_JOURNAL_CHAIN_CORRUPTION".into());
        }
        if r.challenge_nonce.is_empty() || !nonces.insert(r.challenge_nonce) ||
            !identities.insert((r.successor_id, r.epoch)) ||
            !records.insert(r.succession_record_sha256) {
            return Err("SUCCESSION_JOURNAL_REPLAY".into());
        }
        head = r.receipt_sha256;
    }
    Ok((seq, head, nonces, records))
}
struct LocalLock(PathBuf);
impl Drop for LocalLock {
    fn drop(&mut self) { let _ = fs::remove_file(&self.0); }
}
/// Acquire a local exclusive-create lock, requalify the 595 readbacks and
/// append a one-use receipt. A caller-controlled head cannot resist joint
/// rollback of both local history and its expected checkpoint.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    source_journal: &Path,
    highwater_a: &Path, highwater_b: &Path,
    succession_a: &Path, succession_b: &Path,
    highwater_policy: &HighwaterPolicy,
    succession_policy: &SuccessionPolicy,
    external_used_challenges: &[String],
    consumption_journal: &Path,
    expected_prior_head: &str,
) -> Verdict {
    let lock_path = consumption_journal.with_extension("aether596.lock");
    let _lock = match OpenOptions::new().create_new(true).write(true).open(&lock_path) {
        Ok(file) => file, Err(_) => return hold("SUCCESSION_WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard = LocalLock(lock_path);
    let qualified = consumption_succession_595::assess(
        source_journal, highwater_a, highwater_b, succession_a, succession_b,
        highwater_policy, succession_policy,
    );
    if !qualified.documentary_consistent || qualified.independent_historical_custody ||
        qualified.operational_authority != "HOLD" {
        return hold(format!("SUCCESSION_595_FAILED:{}", qualified.reasons.join(",")));
    }
    let signed_bytes = match fs::read(succession_a) {
        Ok(raw) => raw, Err(_) => return hold("SUCCESSION_READBACK_UNAVAILABLE"),
    };
    let signed: SignedSuccession = match serde_json::from_slice(&signed_bytes) {
        Ok(v) => v, Err(_) => return hold("SUCCESSION_READBACK_INVALID"),
    };
    let r = &signed.record;
    if external_used_challenges.contains(&r.challenge_nonce) {
        return hold("EXTERNAL_SUCCESSION_CHALLENGE_REPLAY");
    }
    let (count, head, nonces, records) = match inspect(consumption_journal) {
        Ok(v) => v, Err(e) => return hold(e),
    };
    if expected_prior_head != head { return hold("SUCCESSION_PRIOR_HEAD_MISMATCH"); }
    let record_sha = match consumption_succession_595::succession_hash(r) {
        Ok(v) => v, Err(_) => return hold("SUCCESSION_HASH_FAILED"),
    };
    if nonces.contains(&r.challenge_nonce) || records.contains(&record_sha) {
        return hold("PERSISTENT_SUCCESSION_CHALLENGE_REPLAY");
    }
    let sequence = match count.checked_add(1) {
        Some(v) => v, None => return hold("SUCCESSION_SEQUENCE_OVERFLOW"),
    };
    let mut receipt = Receipt {
        schema: SCHEMA.into(), sequence, previous_sha256: head,
        challenge_nonce: r.challenge_nonce.clone(),
        signed_succession_sha256: sha256_hex(&signed_bytes),
        succession_record_sha256: record_sha,
        inherited_highwater_sha256: r.inherited_highwater_sha256.clone(),
        predecessor_succession_sha256: r.predecessor_succession_sha256.clone(),
        successor_key_sha256: r.new_key_sha256.clone(),
        successor_id: r.new_custodian_id.clone(), epoch: r.epoch,
        receipt_sha256: String::new(),
    };
    receipt.receipt_sha256 = match receipt_hash(&receipt) {
        Ok(v) => v, Err(e) => return hold(e),
    };
    let mut encoded = match serde_json::to_vec(&receipt) {
        Ok(v) => v, Err(_) => return hold("SUCCESSION_RECEIPT_ENCODING_FAILED"),
    };
    encoded.push(b'\n');
    let current_size = match fs::metadata(consumption_journal) {
        Ok(m) => m.len(),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => 0,
        Err(_) => return hold("SUCCESSION_JOURNAL_METADATA_FAILED"),
    };
    if current_size.checked_add(encoded.len() as u64)
        .is_none_or(|n| n > MAX_JOURNAL_BYTES) {
        return hold("SUCCESSION_JOURNAL_CAPACITY_EXCEEDED");
    }
    let mut output = match OpenOptions::new().append(true).create(true).open(consumption_journal) {
        Ok(f) => f, Err(_) => return hold("SUCCESSION_JOURNAL_OPEN_FAILED"),
    };
    if output.write_all(&encoded).is_err() || output.sync_all().is_err() {
        return hold("SUCCESSION_JOURNAL_WRITE_FAILED");
    }
    match inspect(consumption_journal) {
        Ok((n, tip, _, _)) if n == sequence && tip == receipt.receipt_sha256 =>
            Verdict {
                documentary_consistent: true, consumed: true, reasons: vec![],
                local_head_sha256: Some(tip), independent_historical_custody: false,
                operational_authority: "HOLD".into(), physical_act_allowed: false,
                may_recover: false,
            },
        _ => hold("SUCCESSION_JOURNAL_READBACK_FAILED"),
    }
}
