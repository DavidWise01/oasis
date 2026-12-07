//! Root 0 protected historical prefix & one-use witness challenge consumption.
//! This verifies a frozen byte prefix of the successor journal against a
//! caller-retained reference, and records signed witness challenges exactly
//! once. It does NOT establish independent custody or atomic multi-store writes.
use crate::{sha256,signed_successor_highwater::{self,RetainedPin}};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{collections::HashSet,fs::{self,File,OpenOptions},io::Write,path::{Path,PathBuf}};
const DOMAIN:&[u8]=b"ROOT0-PREFIX-WITNESS-V1\0";
const MAGIC:&[u8]=b"ROOT0-WITNESS-CHALLENGES-V1\n";
const ENTRY_LEN:usize=8+8+32+32+32+16;
const MAX_ENTRIES:usize=2048;
const MAX_CHALLENGE:usize=256;
pub const GENESIS:[u8;32]=[0;32];

#[derive(Clone,Debug)]
pub struct WitnessChallenge{
    pub witness_id:[u8;32],
    pub ordinal:u64,
    pub epoch:u64,
    pub retained_prefix_sha256:[u8;32],
    pub retained_checkpoint_sha256:[u8;32],
    pub nonce:Vec<u8>,
    pub signature:[u8;64],
}
impl WitnessChallenge{
    pub fn message(&self)->Result<Vec<u8>,&'static str>{
        if self.nonce.is_empty()||self.nonce.len()>MAX_CHALLENGE{
            return Err("INVALID_WITNESS_CHALLENGE");
        }
        let mut out=DOMAIN.to_vec();
        out.extend_from_slice(&self.witness_id);
        out.extend_from_slice(&self.ordinal.to_be_bytes());
        out.extend_from_slice(&self.epoch.to_be_bytes());
        out.extend_from_slice(&self.retained_prefix_sha256);
        out.extend_from_slice(&self.retained_checkpoint_sha256);
        out.extend_from_slice(&(self.nonce.len() as u16).to_be_bytes());
        out.extend_from_slice(&self.nonce);
        Ok(out)
    }
}
pub struct Trust<'a>{
    pub retained_prefix:&'a [u8],
    pub retained_prefix_sha256:[u8;32],
    pub witness_key:&'a [u8],
    pub witness_key_sha256:[u8;32],
    pub enrolled_witness_id:[u8;32],
    pub retained_ordinal:u64,
    pub retained_tip:[u8;32],
    pub minimum_epoch:u64,
}
#[derive(Debug,Clone)]
pub struct State{
    pub ordinal:u64,
    pub highwater:u64,
    pub tip:[u8;32],
    pub consumed:HashSet<[u8;32]>,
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
pub fn inspect(path:&Path)->Result<State,&'static str>{
    let b=match fs::read(path){
        Ok(x)=>x,Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("WITNESS_LEDGER_READ"),
    };
    let mut s=State{ordinal:0,highwater:0,tip:GENESIS,consumed:HashSet::new()};
    if b.is_empty(){return Ok(s);}
    if !b.starts_with(MAGIC){return Err("WITNESS_LEDGER_MAGIC");}
    let mut i=MAGIC.len();
    while i<b.len(){
        if s.consumed.len()>=MAX_ENTRIES{return Err("WITNESS_LEDGER_CAPACITY");}
        if b.len()-i<ENTRY_LEN{return Err("TORN_WITNESS_RECEIPT");}
        let entry=&b[i..i+ENTRY_LEN];
        let ordinal=u64::from_be_bytes(entry[0..8].try_into().map_err(|_|"TORN_WITNESS_RECEIPT")?);
        let epoch=u64::from_be_bytes(entry[8..16].try_into().map_err(|_|"TORN_WITNESS_RECEIPT")?);
        let mut nonce_hash=[0;32];nonce_hash.copy_from_slice(&entry[16..48]);
        let mut prev=[0;32];prev.copy_from_slice(&entry[48..80]);
        let mut receipt_hash=[0;32];receipt_hash.copy_from_slice(&entry[80..112]);
        // The last 16 bytes are reserved for SHA-256 of the frozen source
        // checkpoint, truncated to 16 bytes only as metadata, not an anchor.
        let mut source_short=[0;16];source_short.copy_from_slice(&entry[112..128]);
        let _=source_short;
        if ordinal!=s.ordinal+1||epoch<s.highwater||prev!=s.tip{
            return Err("WITNESS_LEDGER_ROLLBACK");
        }
        if sha256(&entry[..80])!=receipt_hash{return Err("WITNESS_LEDGER_HASH_CORRUPT");}
        if !s.consumed.insert(nonce_hash){return Err("WITNESS_CHALLENGE_DUPLICATE");}
        s.ordinal=ordinal;s.highwater=epoch;s.tip=receipt_hash;i+=ENTRY_LEN;
    }
    Ok(s)
}
struct WriterLock(PathBuf);
impl Drop for WriterLock{
    fn drop(&mut self){let _=fs::remove_file(&self.0);}
}
#[allow(clippy::too_many_arguments)]
pub fn consume(
    ledger:&Path,successor_journal:&Path,highwater_checkpoint:&Path,
    checkpoint_pin:&RetainedPin<'_>,challenge:&WitnessChallenge,
    trust:&Trust<'_>,expected_tip:[u8;32],expected_ordinal:u64,
)->Verdict{
    let lock_path=ledger.with_extension("witness.lock");
    let _lock=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return deny("WITNESS_LOCK_BUSY"),
    };
    let _guard=WriterLock(lock_path);
    let s=match inspect(ledger){Ok(x)=>x,Err(e)=>return deny(e)};
    if s.tip!=expected_tip||s.ordinal!=expected_ordinal{
        return deny("WITNESS_RETAINED_TIP_MISMATCH");
    }
    if challenge.epoch<trust.minimum_epoch||challenge.epoch<s.highwater{
        return deny("WITNESS_EPOCH_ROLLBACK");
    }
    if s.ordinal as usize>=MAX_ENTRIES{return deny("WITNESS_LEDGER_CAPACITY");}
    let key=sha256(&challenge.nonce);
    if s.consumed.contains(&key){return deny("WITNESS_CHALLENGE_REPLAY");}
    if challenge.witness_id!=trust.enrolled_witness_id||trust.enrolled_witness_id==[0;32]{
        return deny("WITNESS_ID_NOT_ENROLLED");
    }
    if challenge.ordinal!=trust.retained_ordinal||
       challenge.retained_checkpoint_sha256!=checkpoint_pin.exact_checkpoint_sha256{
        return deny("WITNESS_CHECKPOINT_ID_MISMATCH");
    }
    if trust.retained_prefix.is_empty()||
       sha256(trust.retained_prefix)!=trust.retained_prefix_sha256||
       challenge.retained_prefix_sha256!=trust.retained_prefix_sha256{
        return deny("RETAINED_PREFIX_PIN_MISMATCH");
    }
    let before=match fs::read(successor_journal){
        Ok(x)=>x,Err(_)=>return deny("SUCCESSOR_SOURCE_MISSING"),
    };
    if !before.starts_with(trust.retained_prefix){
        return deny("HISTORICAL_PREFIX_CHANGED");
    }
    let verified=signed_successor_highwater::assess(successor_journal,highwater_checkpoint,checkpoint_pin);
    if !verified.documentary_consistent{return deny("SIGNED_HIGHWATER_REJECTED");}
    let checkpoint_raw=match fs::read(highwater_checkpoint){
        Ok(b)=>b,Err(_)=>return deny("SIGNED_HIGHWATER_MISSING"),
    };
    let checkpoint=match signed_successor_highwater::SignedHighwater::decode(&checkpoint_raw){
        Ok(x)=>x,Err(_)=>return deny("SIGNED_HIGHWATER_INVALID"),
    };
    if checkpoint.epoch!=challenge.epoch||checkpoint.ordinal!=challenge.ordinal||
       checkpoint.tip!=trust.retained_tip{
        return deny("WITNESS_HIGHWATER_DIVERGENCE");
    }
    if sha256(trust.witness_key)!=trust.witness_key_sha256{
        return deny("WITNESS_SIGNER_PIN_MISMATCH");
    }
    let key=match VerifyingKey::from_sec1_bytes(trust.witness_key){
        Ok(k)=>k,Err(_)=>return deny("INVALID_WITNESS_KEY"),
    };
    let sig=match Signature::from_slice(&challenge.signature){
        Ok(v)=>v,Err(_)=>return deny("INVALID_WITNESS_SIGNATURE"),
    };
    let message=match challenge.message(){Ok(m)=>m,Err(e)=>return deny(e)};
    if key.verify(&message,&sig).is_err(){return deny("INVALID_WITNESS_SIGNATURE");}
    if fs::read(successor_journal).ok().as_deref()!=Some(before.as_slice()){
        return deny("SOURCE_CHANGED_DURING_ADMISSION");
    }
    let mut entry=Vec::with_capacity(ENTRY_LEN);
    entry.extend_from_slice(&(s.ordinal+1).to_be_bytes());
    entry.extend_from_slice(&challenge.epoch.to_be_bytes());
    entry.extend_from_slice(&sha256(&challenge.nonce));
    entry.extend_from_slice(&s.tip);
    let entry_hash=sha256(&entry);
    entry.extend_from_slice(&entry_hash);
    entry.extend_from_slice(&challenge.retained_checkpoint_sha256[..16]);
    let mut out=if s.ordinal==0{MAGIC.to_vec()}else{Vec::new()};
    out.extend_from_slice(&entry);
    let mut file=match OpenOptions::new().append(true).create(true).open(ledger){
        Ok(f)=>f,Err(_)=>return deny("WITNESS_LEDGER_OPEN"),
    };
    if file.write_all(&out).is_err()||file.sync_all().is_err(){
        return deny("WITNESS_LEDGER_SYNC");
    }
    drop(file);
    let Some(parent)=ledger.parent()else{return deny("WITNESS_NO_PARENT")};
    let dir=match File::open(parent){Ok(f)=>f,Err(_)=>return deny("WITNESS_PARENT_OPEN")};
    if dir.sync_all().is_err(){return deny("WITNESS_PARENT_SYNC");}
    let replay=match inspect(ledger){Ok(x)=>x,Err(e)=>return deny(e)};
    if replay.ordinal!=s.ordinal+1||!replay.consumed.contains(&sha256(&challenge.nonce)){
        return deny("WITNESS_POST_WRITE_READBACK");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
