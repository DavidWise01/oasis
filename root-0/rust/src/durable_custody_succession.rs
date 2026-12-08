//! Root 0 / 025: persistent one-use consumption of a dual-signed custody
//! succession, bound to exact original signed highwater and historical tip.
//! Existing 024 succession has no nonce field: the SHA-256 of its exact
//! frozen signed bytes is the unique challenge identifier. No recovery.
use crate::{
    sha256,
    authenticated_custody_evidence::AuthorityPin,
    custody_highwater_succession::{self,SuccessorPin,SignedSuccession},
    retained_enrollment_highwater::RetainedPin,
};
use std::{collections::HashSet,fs::{self,File,OpenOptions},io::Write,path::{Path,PathBuf}};

const MAGIC:&[u8]=b"ROOT0-CUSTODY-CONSUMPTION-V1\n";
const DOMAIN:&[u8]=b"ROOT0-CUSTODY-CONSUMPTION-RECEIPT-V1\0";
const RECORD_BYTES:usize=8+8+32*7;
const MAX_RECORDS:usize=2048;
pub const GENESIS:[u8;32]=[0;32];
#[derive(Clone,Debug)]
pub struct State {
    pub ordinal:u64,
    pub epoch:u64,
    pub tip:[u8;32],
    pub consumed:HashSet<[u8;32]>,
    pub successors:HashSet<[u8;32]>,
    pub ancestry:Option<([u8;32],[u8;32])>,
}
#[derive(Clone,Debug,PartialEq,Eq)]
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
#[derive(Clone,Debug)]
struct Entry {
    ordinal:u64,epoch:u64,
    parent:[u8;32],original_head:[u8;32],original_tip:[u8;32],
    successor:[u8;32],challenge:[u8;32],previous:[u8;32],hash:[u8;32],
}
fn encode_body(e:&Entry)->Vec<u8>{
    let mut out=DOMAIN.to_vec();
    out.extend_from_slice(&e.ordinal.to_be_bytes());
    out.extend_from_slice(&e.epoch.to_be_bytes());
    for field in [e.parent,e.original_head,e.original_tip,
        e.successor,e.challenge,e.previous]{
        out.extend_from_slice(&field);
    }
    out
}
pub fn inspect(path:&Path)->Result<State,&'static str>{
    let raw=match fs::read(path){
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("CUSTODY_JOURNAL_READ_FAILURE")
    };
    let mut state=State{ordinal:0,epoch:0,tip:GENESIS,
        consumed:HashSet::new(),successors:HashSet::new(),ancestry:None};
    if raw.is_empty(){return Ok(state);}
    if !raw.starts_with(MAGIC){return Err("CUSTODY_JOURNAL_MAGIC");}
    let mut at=MAGIC.len();
    while at<raw.len(){
        if state.consumed.len()>=MAX_RECORDS{return Err("CUSTODY_JOURNAL_CAPACITY");}
        let len=DOMAIN.len()+RECORD_BYTES;
        if raw.len()-at<len{return Err("TORN_CUSTODY_RECEIPT");}
        if !raw[at..].starts_with(DOMAIN){return Err("CUSTODY_RECEIPT_SCHEMA");}
        let data=&raw[at+DOMAIN.len()..at+len];
        let ordinal=u64::from_be_bytes(data[0..8].try_into().map_err(|_|"TORN_CUSTODY_RECEIPT")?);
        let epoch=u64::from_be_bytes(data[8..16].try_into().map_err(|_|"TORN_CUSTODY_RECEIPT")?);
        let mut pos=16;
        let mut field=||{
            let mut result=[0u8;32];
            result.copy_from_slice(&data[pos..pos+32]);
            pos+=32;result
        };
        let e=Entry{ordinal,epoch,parent:field(),original_head:field(),
            original_tip:field(),successor:field(),challenge:field(),
            previous:field(),hash:field()};
        if e.ordinal!=state.ordinal+1||e.epoch<=state.epoch||e.previous!=state.tip{
            return Err("CUSTODY_RECEIPT_ROLLBACK");
        }
        if sha256(&encode_body(&e))!=e.hash{return Err("CUSTODY_RECEIPT_HASH_CORRUPT");}
        let original=(e.original_head,e.original_tip);
        if state.ancestry.is_some_and(|v|v!=original){
            return Err("CUSTODY_ORIGINAL_ANCESTRY_REWRITTEN");
        }
        if !state.consumed.insert(e.challenge)||!state.successors.insert(e.successor){
            return Err("REPLAYED_CUSTODY_SUCCESSOR");
        }
        state.ancestry=Some(original);
        state.ordinal=e.ordinal;state.epoch=e.epoch;state.tip=e.hash;
        at+=len;
    }
    Ok(state)
}
struct WriterLock(PathBuf);
impl Drop for WriterLock {
    fn drop(&mut self){let _=fs::remove_file(&self.0);}
}
/// Fail closed if the journal is corrupt, retained tip mismatches, or source
/// readback changes. Local fsync is NOT cross-system atomic publication.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    receipts:&Path,
    original_journal:&Path,original_highwater:&Path,
    original_pin:&RetainedPin<'_>,
    authority_a:&Path,pin_a:&AuthorityPin<'_>,
    authority_b:&Path,pin_b:&AuthorityPin<'_>,
    signed_file:&Path,successor:&SuccessorPin<'_>,
    expected_ordinal:u64,expected_tip:[u8;32],
    retained_epoch_floor:u64,
)->Verdict {
    let lock_path=receipts.with_extension("custody.lock");
    let _file=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return hold("CUSTODY_WRITER_LOCK_UNAVAILABLE")
    };
    let _guard=WriterLock(lock_path);
    let current=match inspect(receipts){Ok(v)=>v,Err(e)=>return hold(e)};
    if current.ordinal!=expected_ordinal||current.tip!=expected_tip{
        return hold("CUSTODY_RETAINED_TIP_MISMATCH");
    }
    if current.ordinal>0&&current.epoch<retained_epoch_floor{
        return hold("CUSTODY_RETAINED_EPOCH_ROLLBACK");
    }
    if current.ordinal as usize>=MAX_RECORDS{return hold("CUSTODY_JOURNAL_CAPACITY");}
    let frozen=match fs::read(signed_file){
        Ok(v)=>v,Err(_)=>return hold("SUCCESSION_FILE_MISSING")
    };
    let challenge=sha256(&frozen);
    let signed=match SignedSuccession::decode(&frozen){
        Ok(v)=>v,Err(e)=>return hold(e),
    };
    if current.consumed.contains(&challenge)||
       current.successors.contains(&signed.successor_id){
        return hold("CUSTODY_SUCCESSOR_ALREADY_CONSUMED");
    }
    if signed.successor_epoch<=current.epoch||
       signed.successor_epoch<retained_epoch_floor{
        return hold("CUSTODY_SUCCESSOR_EPOCH_ROLLBACK");
    }
    let ancestry=(signed.original_highwater_sha256,signed.original_tip);
    if current.ancestry.is_some_and(|v|v!=ancestry){
        return hold("CUSTODY_ORIGINAL_ANCESTRY_CHANGED");
    }
    let qualified=custody_highwater_succession::assess(
        original_journal,original_highwater,original_pin,
        authority_a,pin_a,authority_b,pin_b,signed_file,successor);
    if !qualified.documentary_consistent{return hold(qualified.reason);}
    if fs::read(signed_file).ok().as_deref()!=Some(frozen.as_slice()){
        return hold("SUCCESSION_CHANGED_DURING_READBACK");
    }
    let ordinal=match current.ordinal.checked_add(1){
        Some(v)=>v,None=>return hold("CUSTODY_JOURNAL_CAPACITY")
    };
    let mut e=Entry{ordinal,epoch:signed.successor_epoch,
        parent:signed.predecessor_record_sha256,
        original_head:signed.original_highwater_sha256,
        original_tip:signed.original_tip,successor:signed.successor_id,
        challenge,previous:current.tip,hash:[0;32]};
    e.hash=sha256(&encode_body(&e));
    let mut body=encode_body(&e);
    body.extend_from_slice(&e.hash);
    if ordinal==1{
        let mut prefix=MAGIC.to_vec();prefix.extend_from_slice(&body);body=prefix;
    }
    let mut file=match OpenOptions::new().append(true).create(true).open(receipts){
        Ok(v)=>v,Err(_)=>return hold("CUSTODY_JOURNAL_OPEN")
    };
    if file.write_all(&body).is_err()||file.sync_all().is_err(){
        return hold("CUSTODY_JOURNAL_WRITE_SYNC")
    }
    drop(file);
    let Some(parent)=receipts.parent()else{return hold("CUSTODY_JOURNAL_PARENT_MISSING")};
    let dir=match File::open(parent){Ok(v)=>v,Err(_)=>return hold("CUSTODY_JOURNAL_DIRECTORY_OPEN")};
    if dir.sync_all().is_err(){return hold("CUSTODY_JOURNAL_DIRECTORY_SYNC");}
    let observed=match inspect(receipts){Ok(v)=>v,Err(e)=>return hold(e)};
    if observed.ordinal!=ordinal||observed.tip!=e.hash||
       observed.epoch!=signed.successor_epoch||
       !observed.consumed.contains(&challenge){
        return hold("CUSTODY_POST_WRITE_READBACK");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
