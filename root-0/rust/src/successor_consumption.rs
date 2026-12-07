//! Root 0 durable successor-enrollment consumption with retained highwater.
//! Documentary only. Local journal+caller tip are NOT independently retained.
//! Interrupted appends stay corrupted: never truncate, repair or auto-recover.
use crate::{
    sha256,
    witness_domains::{SignedWitness,WitnessPin},
    witness_succession::{self,SignedSuccession,SuccessorPin},
};
use std::{
    collections::HashSet,
    fs::{self,File,OpenOptions},
    io::Write,
    path::{Path,PathBuf},
};
const MAGIC:&[u8]=b"ROOT0-SUCCESSOR-CONSUMPTION-V1\n";
const DOMAIN:&[u8]=b"ROOT0-SUCCESSOR-ENTRY-V1\0";
const MAX_BYTES:usize=1_048_576;
const MAX_ENTRIES:usize=2048;
pub const GENESIS:[u8;32]=[0;32];

#[derive(Debug,Clone)]
pub struct State{
    pub ordinal:u64,
    pub highwater_epoch:u64,
    pub tip:[u8;32],
    pub consumed:HashSet<Vec<u8>>,
    pub enrolled_successors:HashSet<[u8;32]>,
    pub original_commitment:Option<([u8;32],u64,u64,[u8;32])>,
}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn deny(reason:&'static str)->Verdict{
    Verdict{documentary_consistent:false,reason,
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
#[derive(Debug,Clone)]
struct Entry{
    ordinal:u64,
    epoch:u64,
    successor:[u8;32],
    challenge:Vec<u8>,
    predecessor_sha:[u8;32],
    original_checkpoint:[u8;32],
    original_ordinal:u64,
    original_highwater:u64,
    original_tip:[u8;32],
    previous:[u8;32],
    hash:[u8;32],
}
fn payload(e:&Entry)->Vec<u8>{
    let mut out=Vec::with_capacity(260+e.challenge.len());
    out.extend_from_slice(DOMAIN);
    out.extend_from_slice(&e.ordinal.to_be_bytes());
    out.extend_from_slice(&e.epoch.to_be_bytes());
    out.extend_from_slice(&e.successor);
    out.extend_from_slice(&(e.challenge.len() as u16).to_be_bytes());
    out.extend_from_slice(&e.challenge);
    out.extend_from_slice(&e.predecessor_sha);
    out.extend_from_slice(&e.original_checkpoint);
    out.extend_from_slice(&e.original_ordinal.to_be_bytes());
    out.extend_from_slice(&e.original_highwater.to_be_bytes());
    out.extend_from_slice(&e.original_tip);
    out.extend_from_slice(&e.previous);
    out
}
fn read_entry(bytes:&[u8],offset:&mut usize)->Result<Entry,&'static str>{
    let start=*offset;
    let prefix=DOMAIN.len()+8+8+32+2;
    if bytes.len().saturating_sub(start)<prefix{return Err("TORN_SUCCESSOR_TAIL");}
    if !bytes[start..].starts_with(DOMAIN){return Err("SUCCESSOR_SCHEMA");}
    let mut i=start+DOMAIN.len();
    let ordinal=u64::from_be_bytes(bytes[i..i+8].try_into().map_err(|_|"TRUNCATED_ORDINAL")?);
    i+=8;
    let epoch=u64::from_be_bytes(bytes[i..i+8].try_into().map_err(|_|"TRUNCATED_EPOCH")?);
    i+=8;
    let mut successor=[0u8;32];successor.copy_from_slice(&bytes[i..i+32]);i+=32;
    let n=u16::from_be_bytes(bytes[i..i+2].try_into().map_err(|_|"TRUNCATED_NONCE")?) as usize;
    i+=2;
    if n==0||n>witness_succession::MAX_CHALLENGE{return Err("INVALID_NONCE_LENGTH");}
    let needed=n+32+32+8+8+32+32+32;
    if bytes.len().saturating_sub(i)<needed{return Err("TORN_SUCCESSOR_TAIL");}
    let challenge=bytes[i..i+n].to_vec();i+=n;
    let mut predecessor_sha=[0u8;32];predecessor_sha.copy_from_slice(&bytes[i..i+32]);i+=32;
    let mut original_checkpoint=[0u8;32];original_checkpoint.copy_from_slice(&bytes[i..i+32]);i+=32;
    let original_ordinal=u64::from_be_bytes(bytes[i..i+8].try_into().map_err(|_|"TRUNCATED_SOURCE_ORDINAL")?);i+=8;
    let original_highwater=u64::from_be_bytes(bytes[i..i+8].try_into().map_err(|_|"TRUNCATED_HIGHWATER")?);i+=8;
    let mut original_tip=[0u8;32];original_tip.copy_from_slice(&bytes[i..i+32]);i+=32;
    let mut previous=[0u8;32];previous.copy_from_slice(&bytes[i..i+32]);i+=32;
    let mut hash=[0u8;32];hash.copy_from_slice(&bytes[i..i+32]);i+=32;
    *offset=i;
    Ok(Entry{ordinal,epoch,successor,challenge,predecessor_sha,
        original_checkpoint,original_ordinal,original_highwater,original_tip,previous,hash})
}
pub fn inspect(path:&Path)->Result<State,&'static str>{
    let raw=match fs::read(path){
        Ok(b)=>b,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("SUCCESSOR_JOURNAL_READ"),
    };
    if raw.len()>MAX_BYTES{return Err("SUCCESSOR_JOURNAL_CAPACITY");}
    let mut state=State{ordinal:0,highwater_epoch:0,tip:GENESIS,
        consumed:HashSet::new(),enrolled_successors:HashSet::new(),
        original_commitment:None};
    if raw.is_empty(){return Ok(state);}
    if !raw.starts_with(MAGIC){return Err("SUCCESSOR_JOURNAL_MAGIC");}
    let mut at=MAGIC.len();
    while at<raw.len(){
        if state.consumed.len()>=MAX_ENTRIES{return Err("SUCCESSOR_JOURNAL_CAPACITY");}
        let entry=read_entry(&raw,&mut at)?;
        if entry.ordinal!=state.ordinal+1||entry.epoch<=state.highwater_epoch||
           entry.previous!=state.tip{
            return Err("SUCCESSOR_ANCESTRY_OR_EPOCH_ROLLBACK");
        }
        if entry.successor==[0;32]||!state.consumed.insert(entry.challenge.clone())||
           !state.enrolled_successors.insert(entry.successor){
            return Err("DUPLICATE_SUCCESSOR_ENROLLMENT");
        }
        let original=(entry.original_checkpoint,entry.original_ordinal,
            entry.original_highwater,entry.original_tip);
        if state.original_commitment.is_some_and(|p|p!=original){
            return Err("ORIGINAL_ANCESTRY_CHANGED");
        }
        if sha256(&payload(&entry))!=entry.hash{return Err("SUCCESSOR_HASH_CORRUPTION");}
        state.original_commitment=Some(original);
        state.ordinal=entry.ordinal;state.highwater_epoch=entry.epoch;state.tip=entry.hash;
    }
    Ok(state)
}
struct Lock(PathBuf);
impl Drop for Lock{
    fn drop(&mut self){let _=fs::remove_file(&self.0);}
}
fn lock_path(path:&Path)->PathBuf{path.with_extension("successor.lock")}
/// Admission requires an exact caller-retained tip and an independently
/// supplied floor. This local lock and journal do not create independent custody.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    path:&Path,original_journal:&Path,external_checkpoint:&Path,
    pinned_checkpoint_sha256:[u8;32],
    previous_a:&SignedWitness,pin_a:&WitnessPin<'_>,
    previous_b:&SignedWitness,pin_b:&WitnessPin<'_>,
    signed:&SignedSuccession,successor:&SuccessorPin<'_>,
    expected_ordinal:u64,expected_tip:[u8;32],retained_epoch_floor:u64,
)->Verdict{
    let lock_path=lock_path(path);
    let _file=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return deny("SUCCESSOR_WRITER_LOCK_UNAVAILABLE")
    };
    let _guard=Lock(lock_path);
    let current=match inspect(path){Ok(s)=>s,Err(e)=>return deny(e)};
    if current.ordinal!=expected_ordinal||current.tip!=expected_tip{
        return deny("SUCCESSOR_RETAINED_TIP_MISMATCH");
    }
    if current.highwater_epoch<retained_epoch_floor&&current.ordinal>0{
        return deny("SUCCESSOR_BELOW_RETAINED_EPOCH");
    }
    if current.consumed.contains(&signed.challenge)||
       current.enrolled_successors.contains(&signed.successor_id){
        return deny("SUCCESSOR_ONE_USE_REPLAY");
    }
    if signed.successor_epoch<retained_epoch_floor||
       signed.successor_epoch<=current.highwater_epoch{
        return deny("SUCCESSOR_EPOCH_ROLLBACK");
    }
    if current.ordinal as usize>=MAX_ENTRIES{return deny("SUCCESSOR_JOURNAL_CAPACITY");}
    let original=(signed.original_checkpoint_sha256,signed.original_ordinal,
        signed.original_highwater,signed.original_tip);
    if current.original_commitment.is_some_and(|v|v!=original){
        return deny("ORIGINAL_ANCESTRY_CHANGED");
    }
    let v=witness_succession::assess(original_journal,external_checkpoint,
        pinned_checkpoint_sha256,previous_a,pin_a,previous_b,pin_b,signed,successor);
    if !v.documentary_consistent{return deny(v.reason);}
    let ordinal=current.ordinal+1;
    let mut entry=Entry{ordinal,epoch:signed.successor_epoch,
        successor:signed.successor_id,challenge:signed.challenge.clone(),
        predecessor_sha:signed.predecessor_witness_sha256,
        original_checkpoint:signed.original_checkpoint_sha256,
        original_ordinal:signed.original_ordinal,
        original_highwater:signed.original_highwater,original_tip:signed.original_tip,
        previous:current.tip,hash:[0;32]};
    entry.hash=sha256(&payload(&entry));
    let mut bytes=payload(&entry);bytes.extend_from_slice(&entry.hash);
    if ordinal==1{let mut first=MAGIC.to_vec();first.extend_from_slice(&bytes);bytes=first;}
    let old=match fs::metadata(path){
        Ok(m)=>m.len(),
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>0,
        Err(_)=>return deny("SUCCESSOR_METADATA_FAILURE"),
    };
    if old.checked_add(bytes.len() as u64).is_none_or(|n|n>MAX_BYTES as u64){
        return deny("SUCCESSOR_JOURNAL_CAPACITY");
    }
    let mut f=match OpenOptions::new().append(true).create(true).open(path){
        Ok(f)=>f,Err(_)=>return deny("SUCCESSOR_JOURNAL_OPEN_FAILURE"),
    };
    if f.write_all(&bytes).is_err()||f.sync_all().is_err(){
        return deny("SUCCESSOR_WRITE_OR_SYNC_FAILURE");
    }
    drop(f);
    let Some(parent)=path.parent() else{return deny("SUCCESSOR_NO_DIRECTORY")};
    let dir=match File::open(parent){Ok(f)=>f,Err(_)=>return deny("SUCCESSOR_DIRECTORY_OPEN")};
    if dir.sync_all().is_err(){return deny("SUCCESSOR_DIRECTORY_SYNC_FAILURE");}
    let observed=match inspect(path){Ok(v)=>v,Err(e)=>return deny(e)};
    if observed.ordinal!=ordinal||observed.tip!=entry.hash||
       observed.highwater_epoch!=signed.successor_epoch||
       !observed.consumed.contains(&signed.challenge){
        return deny("SUCCESSOR_POST_WRITE_READBACK_FAILURE");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
