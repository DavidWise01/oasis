//! Root 0 durable one-use witness succession admission.
//! The original witness history and its original signed highwater are
//! read-only. Local append+fsync is not atomic across independent authorities.
//! A retained local tip is not independently administered custody.
use crate::{
    sha256,
    witness_highwater_succession::{self,Retained,WitnessEnrollment,WitnessHead},
};
use std::{
    collections::HashSet,
    fs::{self,File,OpenOptions},
    io::Write,
    path::{Path,PathBuf},
};

const MAGIC:&[u8]=b"ROOT0-DURABLE-WITNESS-ENROLLMENT-V1\n";
const DOMAIN:&[u8]=b"ROOT0-DURABLE-WITNESS-ENTRY-V1\0";
const ENTRY_LEN:usize=8+8+32*7;
const MAX_ENTRIES:usize=2048;
pub const GENESIS:[u8;32]=[0;32];

#[derive(Debug,Clone)]
pub struct State {
    pub ordinal:u64,
    pub highwater_epoch:u64,
    pub tip:[u8;32],
    pub challenges:HashSet<[u8;32]>,
    pub witnesses:HashSet<[u8;32]>,
    pub original_prefix_sha256:Option<[u8;32]>,
}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct Verdict {
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn hold(reason:&'static str)->Verdict {
    Verdict{documentary_consistent:false,reason,independent_custody:false,
        may_recover:false,physical_act_allowed:false}
}
#[derive(Clone)]
struct Entry{
    ordinal:u64,epoch:u64,
    nonce_sha:[u8;32],successor_id:[u8;32],
    source_prefix:[u8;32],parent_tip:[u8;32],
    signed_message_sha:[u8;32],previous:[u8;32],hash:[u8;32],
}
fn bytes_without_hash(e:&Entry)->Vec<u8>{
    let mut out=Vec::with_capacity(DOMAIN.len()+ENTRY_LEN-32);
    out.extend_from_slice(DOMAIN);
    out.extend_from_slice(&e.ordinal.to_be_bytes());
    out.extend_from_slice(&e.epoch.to_be_bytes());
    out.extend_from_slice(&e.nonce_sha);
    out.extend_from_slice(&e.successor_id);
    out.extend_from_slice(&e.source_prefix);
    out.extend_from_slice(&e.parent_tip);
    out.extend_from_slice(&e.signed_message_sha);
    out.extend_from_slice(&e.previous);
    out
}
pub fn inspect(path:&Path)->Result<State,&'static str>{
    let raw=match fs::read(path){
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("ENROLLMENT_JOURNAL_READ"),
    };
    let mut s=State{ordinal:0,highwater_epoch:0,tip:GENESIS,
        challenges:HashSet::new(),witnesses:HashSet::new(),original_prefix_sha256:None};
    if raw.is_empty(){return Ok(s);}
    if !raw.starts_with(MAGIC){return Err("ENROLLMENT_JOURNAL_MAGIC");}
    let length=DOMAIN.len()+ENTRY_LEN;
    let mut at=MAGIC.len();
    while at<raw.len(){
        if s.challenges.len()>=MAX_ENTRIES{return Err("ENROLLMENT_CAPACITY");}
        if raw.len()-at<length{return Err("TORN_ENROLLMENT_TAIL");}
        if &raw[at..at+DOMAIN.len()]!=DOMAIN{return Err("ENROLLMENT_SCHEMA");}
        let start=at+DOMAIN.len();
        let part=&raw[start..start+ENTRY_LEN];
        let ordinal=u64::from_be_bytes(part[0..8].try_into().map_err(|_|"TORN_ENROLLMENT_TAIL")?);
        let epoch=u64::from_be_bytes(part[8..16].try_into().map_err(|_|"TORN_ENROLLMENT_TAIL")?);
        let mut pos=16;
        let mut field=||{
            let mut v=[0u8;32];v.copy_from_slice(&part[pos..pos+32]);pos+=32;v
        };
        let nonce_sha=field();let successor_id=field();let source_prefix=field();
        let parent_tip=field();let signed_message_sha=field();let previous=field();
        let hash=field();
        let e=Entry{ordinal,epoch,nonce_sha,successor_id,source_prefix,
            parent_tip,signed_message_sha,previous,hash};
        if ordinal!=s.ordinal+1||epoch<=s.highwater_epoch||previous!=s.tip{
            return Err("ENROLLMENT_ROLLBACK_OR_CHAIN");
        }
        if sha256(&bytes_without_hash(&e))!=e.hash{return Err("ENROLLMENT_HASH_CORRUPT");}
        if s.original_prefix_sha256.is_some_and(|v|v!=source_prefix){
            return Err("HISTORICAL_PREFIX_REWRITTEN");
        }
        if !s.challenges.insert(nonce_sha)||!s.witnesses.insert(successor_id){
            return Err("REPLAYED_SUCCESSOR_ENROLLMENT");
        }
        s.ordinal=ordinal;s.highwater_epoch=epoch;s.tip=hash;
        s.original_prefix_sha256=Some(source_prefix);
        at+=length;
    }
    Ok(s)
}
struct Lock(PathBuf);
impl Drop for Lock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
/// One-use admission requires an externally supplied retained tip and
/// epoch floor; local fsync does not prove protected external retention.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    ledger:&Path,
    original_journal:&Path,
    witness_journal:&Path,
    prior:&WitnessHead,prior_pin:&WitnessEnrollment<'_>,
    next:&WitnessHead,next_pin:&WitnessEnrollment<'_>,
    retained:&Retained<'_>,
    expected_ordinal:u64,expected_tip:[u8;32],
    retained_epoch_floor:u64,
)->Verdict{
    let lock_path=ledger.with_extension("enrollment.lock");
    let _lock=match OpenOptions::new().create_new(true).write(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return hold("ENROLLMENT_WRITER_LOCK_UNAVAILABLE"),
    };
    let _guard=Lock(lock_path);
    let state=match inspect(ledger){Ok(s)=>s,Err(e)=>return hold(e)};
    if state.ordinal!=expected_ordinal||state.tip!=expected_tip{
        return hold("ENROLLMENT_RETAINED_TIP_MISMATCH");
    }
    if state.ordinal>0&&state.highwater_epoch<retained_epoch_floor{
        return hold("ENROLLMENT_BELOW_RETAINED_FLOOR");
    }
    let nonce_sha=sha256(&next.nonce);
    if state.challenges.contains(&nonce_sha)||state.witnesses.contains(&next.witness_id){
        return hold("ENROLLMENT_CHALLENGE_OR_ID_REPLAY");
    }
    if next.epoch<retained_epoch_floor||next.epoch<=state.highwater_epoch{
        return hold("ENROLLMENT_EPOCH_ROLLBACK");
    }
    if state.ordinal as usize>=MAX_ENTRIES{return hold("ENROLLMENT_CAPACITY");}
    if state.original_prefix_sha256.is_some_and(|h|h!=retained.exact_prefix_sha256){
        return hold("ENROLLMENT_HISTORICAL_PREFIX_CHANGED");
    }
    let reviewed=witness_highwater_succession::assess(original_journal,witness_journal,
        prior,prior_pin,next,next_pin,retained);
    if !reviewed.documentary_consistent{return hold(reviewed.reason);}
    let msg=match next.message(){Ok(b)=>b,Err(_)=>return hold("INVALID_SUCCESSOR_MESSAGE")};
    let ordinal=match state.ordinal.checked_add(1){Some(n)=>n,None=>return hold("ENROLLMENT_CAPACITY")};
    let mut e=Entry{ordinal,epoch:next.epoch,nonce_sha,successor_id:next.witness_id,
        source_prefix:retained.exact_prefix_sha256,parent_tip:next.parent_tip,
        signed_message_sha:sha256(&msg),previous:state.tip,hash:[0;32]};
    e.hash=sha256(&bytes_without_hash(&e));
    let mut encoded=bytes_without_hash(&e);
    encoded.extend_from_slice(&e.hash);
    if ordinal==1{
        let mut header=MAGIC.to_vec();header.extend_from_slice(&encoded);encoded=header;
    }
    let mut file=match OpenOptions::new().append(true).create(true).open(ledger){
        Ok(f)=>f,Err(_)=>return hold("ENROLLMENT_JOURNAL_OPEN_FAILURE")
    };
    if file.write_all(&encoded).is_err()||file.sync_all().is_err(){
        return hold("ENROLLMENT_WRITE_OR_SYNC_FAILURE");
    }
    drop(file);
    let Some(parent)=ledger.parent() else{return hold("ENROLLMENT_PARENT_MISSING")};
    let dir=match File::open(parent){Ok(f)=>f,Err(_)=>return hold("ENROLLMENT_DIRECTORY_OPEN_FAILURE")};
    if dir.sync_all().is_err(){return hold("ENROLLMENT_DIRECTORY_SYNC_FAILURE");}
    let observed=match inspect(ledger){Ok(s)=>s,Err(e)=>return hold(e)};
    if observed.ordinal!=ordinal||observed.tip!=e.hash||
       observed.highwater_epoch!=next.epoch||
       !observed.challenges.contains(&nonce_sha)||
       observed.original_prefix_sha256!=Some(retained.exact_prefix_sha256){
        return hold("ENROLLMENT_POST_WRITE_READBACK");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
