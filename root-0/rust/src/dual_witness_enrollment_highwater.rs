//! Dual P-256 witness endorsement of retained enrollment highwater.
//! Durable local one-use admission; independent control remains unproven.
//! Holds on any corruption, stale source, competing signed head or replay.
//! Never repairs source, grants recovery or authorizes a physical act.
use crate::{
    retained_enrollment_highwater::{self,RetainedPin},
    sha256,
};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{collections::HashSet,fs::{self,File,OpenOptions},io::Write,path::{Path,PathBuf}};

const DOMAIN:&[u8]=b"ROOT0-DUAL-ENROLLMENT-WITNESS-V1\0";
const MAGIC:&[u8]=b"ROOT0-DUAL-WITNESS-CONSUMPTION-V1\n";
const ENTRY_DOMAIN:&[u8]=b"ROOT0-DUAL-WITNESS-RECEIPT-V1\0";
const ENTRY_LEN:usize=8+8+32+32+32+32;
const MAX_ENTRIES:usize=2048;
pub const GENESIS:[u8;32]=[0;32];

#[derive(Debug,Clone)]
pub struct Endorsement{
    pub witness_id:[u8;32],
    pub control_domain:[u8;32],
    pub head_sha256:[u8;32],
    pub epoch:u64,
    pub ordinal:u64,
    pub nonce:Vec<u8>,
    pub signature:[u8;64],
}
impl Endorsement {
    pub fn message(&self)->Result<Vec<u8>,&'static str>{
        if self.nonce.is_empty()||self.nonce.len()>256{
            return Err("INVALID_WITNESS_NONCE");
        }
        let mut out=DOMAIN.to_vec();
        out.extend_from_slice(&self.witness_id);
        out.extend_from_slice(&self.control_domain);
        out.extend_from_slice(&self.head_sha256);
        out.extend_from_slice(&self.epoch.to_be_bytes());
        out.extend_from_slice(&self.ordinal.to_be_bytes());
        out.extend_from_slice(&(self.nonce.len() as u16).to_be_bytes());
        out.extend_from_slice(&self.nonce);
        Ok(out)
    }
}
pub struct Enrollment<'a>{
    pub witness_id:[u8;32],
    pub control_domain:[u8;32],
    pub public_key_sec1:&'a [u8],
    pub public_key_sha256:[u8;32],
    /// Caller assertion only, not an authenticated custody attestation.
    pub independent_control_attested:bool,
}
#[derive(Debug,Clone)]
pub struct State{
    pub ordinal:u64,
    pub epoch:u64,
    pub tip:[u8;32],
    pub consumed:HashSet<[u8;32]>,
    pub historical_head:Option<[u8;32]>,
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
fn verify_endorsement(e:&Endorsement,p:&Enrollment<'_>)->Result<(),&'static str>{
    if e.witness_id==[0;32]||e.control_domain==[0;32]||
       e.witness_id!=p.witness_id||e.control_domain!=p.control_domain{
        return Err("WITNESS_ENROLLMENT_MISMATCH");
    }
    if !p.independent_control_attested{return Err("CONTROL_ATTESTATION_MISSING");}
    if sha256(p.public_key_sec1)!=p.public_key_sha256{
        return Err("WITNESS_PUBLIC_KEY_PIN_MISMATCH");
    }
    let key=VerifyingKey::from_sec1_bytes(p.public_key_sec1)
        .map_err(|_|"INVALID_WITNESS_PUBLIC_KEY")?;
    let signature=Signature::from_slice(&e.signature)
        .map_err(|_|"INVALID_WITNESS_SIGNATURE")?;
    let msg=e.message()?;
    key.verify(&msg,&signature).map_err(|_|"INVALID_WITNESS_SIGNATURE")
}
fn payload(ordinal:u64,epoch:u64,nonce:[u8;32],head:[u8;32],previous:[u8;32])->Vec<u8>{
    let mut b=ENTRY_DOMAIN.to_vec();
    b.extend_from_slice(&ordinal.to_be_bytes());
    b.extend_from_slice(&epoch.to_be_bytes());
    b.extend_from_slice(&nonce);
    b.extend_from_slice(&head);
    b.extend_from_slice(&previous);
    b
}
pub fn inspect(path:&Path)->Result<State,&'static str>{
    let raw=match fs::read(path){
        Ok(v)=>v,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound=>Vec::new(),
        Err(_)=>return Err("DUAL_LEDGER_READ_FAILURE"),
    };
    let mut state=State{ordinal:0,epoch:0,tip:GENESIS,
        consumed:HashSet::new(),historical_head:None};
    if raw.is_empty(){return Ok(state);}
    if !raw.starts_with(MAGIC){return Err("DUAL_LEDGER_MAGIC_MISMATCH");}
    let mut pos=MAGIC.len();
    while pos<raw.len(){
        if state.consumed.len()>=MAX_ENTRIES{return Err("DUAL_LEDGER_CAPACITY");}
        let size=ENTRY_DOMAIN.len()+ENTRY_LEN;
        if raw.len()-pos<size{return Err("TORN_DUAL_WITNESS_TAIL");}
        if !raw[pos..].starts_with(ENTRY_DOMAIN){return Err("DUAL_LEDGER_SCHEMA");}
        let e=&raw[pos+ENTRY_DOMAIN.len()..pos+size];
        let ordinal=u64::from_be_bytes(e[0..8].try_into().map_err(|_|"TORN_DUAL_WITNESS_TAIL")?);
        let epoch=u64::from_be_bytes(e[8..16].try_into().map_err(|_|"TORN_DUAL_WITNESS_TAIL")?);
        let mut nonce=[0;32];nonce.copy_from_slice(&e[16..48]);
        let mut head=[0;32];head.copy_from_slice(&e[48..80]);
        let mut prev=[0;32];prev.copy_from_slice(&e[80..112]);
        let mut hash=[0;32];hash.copy_from_slice(&e[112..144]);
        if ordinal!=state.ordinal+1||epoch<state.epoch||prev!=state.tip{
            return Err("DUAL_LEDGER_ANCESTRY_OR_ROLLBACK");
        }
        if sha256(&payload(ordinal,epoch,nonce,head,prev))!=hash{
            return Err("DUAL_LEDGER_HASH_CORRUPT");
        }
        if state.historical_head.is_some_and(|h|h!=head){
            return Err("COMPETING_HISTORICAL_HEAD");
        }
        if !state.consumed.insert(nonce){return Err("DUAL_WITNESS_CHALLENGE_REPLAY");}
        state.ordinal=ordinal;state.epoch=epoch;state.tip=hash;
        state.historical_head=Some(head);pos+=size;
    }
    Ok(state)
}
struct Lock(PathBuf);
impl Drop for Lock{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
/// Requires trusted caller-held signed checkpoint bytes/key pin and prior
/// locally retained receipt tip; does not establish independent custody.
#[allow(clippy::too_many_arguments)]
pub fn consume(
    ledger:&Path,original_enrollments:&Path,signed_highwater:&Path,
    pin:&RetainedPin<'_>,
    a:&Endorsement,pa:&Enrollment<'_>,
    b:&Endorsement,pb:&Enrollment<'_>,
    expected_ordinal:u64,expected_tip:[u8;32],retained_epoch_floor:u64,
)->Verdict{
    let lock_path=ledger.with_extension("dual.lock");
    let _lock=match OpenOptions::new().write(true).create_new(true).open(&lock_path){
        Ok(f)=>f,Err(_)=>return deny("DUAL_WITNESS_WRITER_LOCK_UNAVAILABLE")
    };
    let _guard=Lock(lock_path);
    let state=match inspect(ledger){Ok(s)=>s,Err(e)=>return deny(e)};
    if state.ordinal!=expected_ordinal||state.tip!=expected_tip{
        return deny("DUAL_RETAINED_TIP_MISMATCH");
    }
    if state.ordinal>0&&state.epoch<retained_epoch_floor{
        return deny("DUAL_BELOW_RETAINED_FLOOR");
    }
    if pa.witness_id==pb.witness_id||pa.control_domain==pb.control_domain||
       pa.public_key_sha256==pb.public_key_sha256{
        return deny("WITNESS_TRUST_DOMAIN_COLLISION");
    }
    // Both signatures bind the exact same frozen retained highwater.
    if a.head_sha256!=b.head_sha256||a.epoch!=b.epoch||a.ordinal!=b.ordinal{
        return deny("COMPETING_SIGNED_HIGHWATER");
    }
    if a.nonce!=b.nonce{return deny("WITNESS_NONCE_DISAGREEMENT");}
    let nonce_hash=sha256(&a.nonce);
    if state.consumed.contains(&nonce_hash){
        return deny("DURABLE_WITNESS_CHALLENGE_REPLAY");
    }
    if a.epoch<retained_epoch_floor||a.epoch<state.epoch{
        return deny("DUAL_EPOCH_ROLLBACK");
    }
    if let Err(e)=verify_endorsement(a,pa){return deny(e);}
    if let Err(e)=verify_endorsement(b,pb){return deny(e);}
    let original=retained_enrollment_highwater::assess(
        original_enrollments,signed_highwater,pin);
    if !original.documentary_consistent{return deny("ORIGINAL_HIGHWATER_REJECTED");}
    if a.head_sha256!=pin.exact_signed_bytes_sha256{
        return deny("SIGNED_HEAD_PIN_MISMATCH");
    }
    let frozen=match fs::read(signed_highwater){
        Ok(v)=>v,Err(_)=>return deny("SIGNED_HEAD_MISSING"),
    };
    let head=match retained_enrollment_highwater::SignedHead::decode(&frozen){
        Ok(v)=>v,Err(_)=>return deny("SIGNED_HEAD_INVALID"),
    };
    if head.ordinal!=a.ordinal||head.epoch!=a.epoch{
        return deny("WITNESS_HIGHWATER_DIVERGENCE");
    }
    if state.historical_head.is_some_and(|x|x!=a.head_sha256){
        return deny("COMPETING_HISTORICAL_HEAD");
    }
    if state.consumed.len()>=MAX_ENTRIES{return deny("DUAL_LEDGER_CAPACITY");}
    let ordinal=match state.ordinal.checked_add(1){
        Some(v)=>v,None=>return deny("DUAL_LEDGER_CAPACITY"),
    };
    let mut bytes=payload(ordinal,a.epoch,nonce_hash,a.head_sha256,state.tip);
    let hash=sha256(&bytes);
    bytes.extend_from_slice(&hash);
    if ordinal==1{
        let mut first=MAGIC.to_vec();first.extend_from_slice(&bytes);bytes=first;
    }
    let mut file=match OpenOptions::new().append(true).create(true).open(ledger){
        Ok(f)=>f,Err(_)=>return deny("DUAL_LEDGER_OPEN_FAILURE"),
    };
    if file.write_all(&bytes).is_err()||file.sync_all().is_err(){
        return deny("DUAL_LEDGER_WRITE_OR_SYNC_FAILURE");
    }
    drop(file);
    let Some(parent)=ledger.parent()else{return deny("DUAL_LEDGER_NO_PARENT")};
    let dir=match File::open(parent){Ok(v)=>v,Err(_)=>return deny("DUAL_LEDGER_DIRECTORY_OPEN")};
    if dir.sync_all().is_err(){return deny("DUAL_LEDGER_DIRECTORY_SYNC");}
    let after=match inspect(ledger){Ok(v)=>v,Err(e)=>return deny(e)};
    if after.ordinal!=ordinal||after.tip!=hash||
       after.epoch!=a.epoch||after.historical_head!=Some(a.head_sha256)||
       !after.consumed.contains(&nonce_hash){
        return deny("DUAL_LEDGER_READBACK_FAILURE");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
