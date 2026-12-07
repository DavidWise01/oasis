//! Root 0 — durable, one-use challenge consumption and retained highwater.
//! Fail closed: filesystem journal and caller-supplied tip are NOT independent custody.
use crate::{sha256, verify, Pins, Receipt, SignedCheckpoint, Verdict};
use std::{
    collections::HashSet,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
};

const MAGIC: &[u8] = b"ROOT0-ONEUSE-V1\n";
const ENTRY: &[u8] = b"R0U1";
const MAX_JOURNAL_BYTES: u64 = 1_048_576;
const MAX_ENTRIES: usize = 4096;
pub const GENESIS: [u8; 32] = [0u8; 32];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entry {
    pub ordinal: u64,
    pub epoch: u64,
    pub challenge: Vec<u8>,
    pub receipt_digest: [u8; 32],
    pub previous: [u8; 32],
    pub hash: [u8; 32],
}
#[derive(Debug)]
pub struct State {
    pub ordinal: u64,
    pub highwater: u64,
    pub tip: [u8; 32],
    pub consumed: HashSet<Vec<u8>>,
}
fn error(tag: &'static str) -> Result<State, &'static str> {
    Err(tag)
}
fn entry_prefix(e: &Entry) -> Vec<u8> {
    let mut out = Vec::with_capacity(4 + 8 + 8 + 2 + e.challenge.len() + 64);
    out.extend_from_slice(ENTRY);
    out.extend_from_slice(&e.ordinal.to_be_bytes());
    out.extend_from_slice(&e.epoch.to_be_bytes());
    out.extend_from_slice(&(e.challenge.len() as u16).to_be_bytes());
    out.extend_from_slice(&e.challenge);
    out.extend_from_slice(&e.receipt_digest);
    out.extend_from_slice(&e.previous);
    out
}
fn parse_entry(bytes: &[u8], offset: &mut usize) -> Result<Entry, &'static str> {
    let fixed = 4 + 8 + 8 + 2;
    if bytes.len().saturating_sub(*offset) < fixed {
        return Err("TORN_JOURNAL_TAIL");
    }
    let start = *offset;
    if &bytes[start..start + 4] != ENTRY {
        return Err("JOURNAL_SCHEMA_MISMATCH");
    }
    let ordinal = u64::from_be_bytes(bytes[start+4..start+12].try_into().unwrap());
    let epoch = u64::from_be_bytes(bytes[start+12..start+20].try_into().unwrap());
    let n = u16::from_be_bytes(bytes[start+20..start+22].try_into().unwrap()) as usize;
    if n == 0 || n > crate::MAX_CHALLENGE_BYTES {
        return Err("INVALID_CHALLENGE_LENGTH");
    }
    let length = fixed + n + 32 + 32 + 32;
    if bytes.len().saturating_sub(*offset) < length {
        return Err("TORN_JOURNAL_TAIL");
    }
    let chunk = &bytes[start..start + length];
    let challenge = chunk[22..22+n].to_vec();
    let mut digest = [0u8;32];
    digest.copy_from_slice(&chunk[22+n..54+n]);
    let mut previous = [0u8;32];
    previous.copy_from_slice(&chunk[54+n..86+n]);
    let mut hash = [0u8;32];
    hash.copy_from_slice(&chunk[86+n..118+n]);
    *offset += length;
    Ok(Entry{ordinal,epoch,challenge,receipt_digest:digest,previous,hash})
}
pub fn inspect(journal: &Path) -> Result<State, &'static str> {
    let bytes = match fs::read(journal) {
        Ok(v) => v,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Vec::new(),
        Err(_) => return error("JOURNAL_READ_FAILURE"),
    };
    if bytes.len() as u64 > MAX_JOURNAL_BYTES {
        return error("JOURNAL_CAPACITY");
    }
    let mut state = State {
        ordinal:0,highwater:0,tip:GENESIS,consumed:HashSet::new()
    };
    if bytes.is_empty() {
        return Ok(state);
    }
    if !bytes.starts_with(MAGIC) {
        return error("JOURNAL_MAGIC_MISMATCH");
    }
    let mut offset = MAGIC.len();
    while offset < bytes.len() {
        if state.consumed.len() >= MAX_ENTRIES {
            return error("JOURNAL_CAPACITY");
        }
        let e = parse_entry(&bytes, &mut offset)?;
        let next = state.ordinal.checked_add(1).ok_or("ORDINAL_OVERFLOW")?;
        if e.ordinal != next || e.previous != state.tip || e.epoch < state.highwater {
            return error("JOURNAL_CHAIN_OR_HIGHWATER_CORRUPTION");
        }
        if !state.consumed.insert(e.challenge.clone()) {
            return error("JOURNAL_CHALLENGE_REPLAY");
        }
        if sha256(&entry_prefix(&e)) != e.hash {
            return error("JOURNAL_HASH_CORRUPTION");
        }
        state.ordinal=e.ordinal;
        state.highwater=e.epoch;
        state.tip=e.hash;
    }
    Ok(state)
}

struct WriterLock(PathBuf);
impl Drop for WriterLock {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}
fn lock_path(journal: &Path) -> PathBuf {
    journal.with_extension("root0.lock")
}
#[allow(clippy::too_many_arguments)]
pub fn consume(
    journal: &Path,
    records: &[Receipt],
    checkpoint: &SignedCheckpoint,
    public_sec1: &[u8],
    pins: &Pins<'_>,
    expected_ordinal: u64,
    expected_tip: [u8; 32],
    retained_minimum_highwater: u64,
) -> Verdict {
    // Open a create_new lock, rejecting concurrent writers and stale locks.
    let lockfile = match OpenOptions::new().write(true).create_new(true)
        .open(lock_path(journal)) {
        Ok(v)=>v,
        Err(_)=>return denied("WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard = WriterLock(lock_path(journal));
    let _held_lock = lockfile;
    let mut state = match inspect(journal) {
        Ok(s)=>s,Err(e)=>return denied(e),
    };
    if state.ordinal != expected_ordinal || state.tip != expected_tip {
        return denied("RETAINED_TIP_MISMATCH");
    }
    if state.highwater < retained_minimum_highwater {
        return denied("JOURNAL_BELOW_RETAINED_FLOOR");
    }
    if checkpoint.epoch < state.highwater || checkpoint.epoch < retained_minimum_highwater {
        return denied("PROPOSED_HIGHWATER_ROLLBACK");
    }
    if state.consumed.contains(&checkpoint.challenge) {
        return denied("PERSISTENT_CHALLENGE_REPLAY");
    }
    if state.consumed.len() >= MAX_ENTRIES {
        return denied("JOURNAL_CAPACITY");
    }
    // Cryptographic verification remains read-only until all checks succeed.
    let validated = verify(records, checkpoint, public_sec1, pins);
    if !validated.consistent {
        return validated;
    }
    if checkpoint.challenge.is_empty() || checkpoint.challenge.len() > crate::MAX_CHALLENGE_BYTES {
        return denied("INVALID_CHALLENGE");
    }
    let ordinal = match state.ordinal.checked_add(1) {
        Some(n)=>n,None=>return denied("ORDINAL_OVERFLOW"),
    };
    let mut entry = Entry {
        ordinal,
        epoch: checkpoint.epoch,
        challenge: checkpoint.challenge.clone(),
        receipt_digest: checkpoint.digest,
        previous:state.tip,
        hash:GENESIS,
    };
    entry.hash=sha256(&entry_prefix(&entry));
    let mut encoded=entry_prefix(&entry);
    encoded.extend_from_slice(&entry.hash);
    if state.ordinal == 0 {
        encoded.splice(0..0, MAGIC.iter().copied());
    }
    let old_len = match fs::metadata(journal) {
        Ok(m)=>m.len(),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound => 0,
        Err(_)=>return denied("JOURNAL_METADATA_FAILURE")
    };
    if old_len.checked_add(encoded.len() as u64)
        .is_none_or(|n|n > MAX_JOURNAL_BYTES) {
        return denied("JOURNAL_CAPACITY");
    }
    let mut f = match OpenOptions::new().append(true).create(true).open(journal) {
        Ok(f)=>f,Err(_)=>return denied("JOURNAL_OPEN_FAILURE")
    };
    if f.write_all(&encoded).is_err() || f.sync_all().is_err() {
        return denied("JOURNAL_WRITE_OR_SYNC_FAILURE");
    }
    drop(f);
    // Sync the parent-directory metadata when supported; fail closed otherwise.
    let Some(parent) = journal.parent() else {return denied("NO_PARENT_DIRECTORY")};
    let dir = match File::open(parent) {
        Ok(f)=>f,Err(_)=>return denied("DIRECTORY_OPEN_FAILURE")
    };
    if dir.sync_all().is_err() {
        return denied("DIRECTORY_SYNC_FAILURE");
    }
    // Verify on-disk complete ancestry and tip after the append.
    state = match inspect(journal) {
        Ok(s)=>s,Err(e)=>return denied(e),
    };
    if state.ordinal != ordinal || state.tip != entry.hash ||
       state.highwater != checkpoint.epoch ||
       !state.consumed.contains(&checkpoint.challenge) {
        return denied("POST_WRITE_READBACK_FAILURE");
    }
    Verdict{consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,physical_act_allowed:false}
}
fn denied(reason:&'static str)->Verdict {
    Verdict{consistent:false,reason,independent_custody:false,
        physical_act_allowed:false}
}
pub fn journal_bytes(path: &Path) -> std::io::Result<Vec<u8>> {
    let mut v = Vec::new();
    File::open(path)?.read_to_end(&mut v)?;
    Ok(v)
}
