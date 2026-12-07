//! Read-only signed historical highwater for Root 0 durable enrollments.
//! Real P-256 verification and exact local byte readback; independently
//! administered custody and crash-atomic cross-domain publication remain HOLD.
use crate::{durable_witness_enrollment,sha256};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{fs,path::Path};

const DOMAIN:&[u8]=b"ROOT0-RETAINED-ENROLLMENT-HIGHWATER-V1\0";
pub const LENGTH:usize=DOMAIN.len()+8+8+32+32+32+64;
#[derive(Clone,Debug)]
pub struct SignedHead{
    pub ordinal:u64,
    pub epoch:u64,
    pub tip:[u8;32],
    pub journal_sha256:[u8;32],
    pub historical_prefix_sha256:[u8;32],
    pub signature:[u8;64],
}
impl SignedHead{
    pub fn message(&self)->Vec<u8>{
        let mut b=DOMAIN.to_vec();
        b.extend_from_slice(&self.ordinal.to_be_bytes());
        b.extend_from_slice(&self.epoch.to_be_bytes());
        b.extend_from_slice(&self.tip);
        b.extend_from_slice(&self.journal_sha256);
        b.extend_from_slice(&self.historical_prefix_sha256);
        b
    }
    pub fn encode(&self)->Vec<u8>{
        let mut b=self.message();b.extend_from_slice(&self.signature);b
    }
    pub fn decode(raw:&[u8])->Result<Self,&'static str>{
        if raw.len()!=LENGTH||!raw.starts_with(DOMAIN){
            return Err("HIGHWATER_SCHEMA_OR_LENGTH");
        }
        let mut at=DOMAIN.len();
        let ordinal=u64::from_be_bytes(raw[at..at+8].try_into().map_err(|_|"HIGHWATER_LENGTH")?);at+=8;
        let epoch=u64::from_be_bytes(raw[at..at+8].try_into().map_err(|_|"HIGHWATER_LENGTH")?);at+=8;
        let mut field=||{let mut x=[0u8;32];x.copy_from_slice(&raw[at..at+32]);at+=32;x};
        let tip=field();let journal_sha256=field();let historical_prefix_sha256=field();
        let mut signature=[0u8;64];signature.copy_from_slice(&raw[at..at+64]);
        Ok(Self{ordinal,epoch,tip,journal_sha256,historical_prefix_sha256,signature})
    }
}
pub struct RetainedPin<'a>{
    pub exact_signed_bytes_sha256:[u8;32],
    pub signer_sec1:&'a [u8],
    pub signer_key_sha256:[u8;32],
    pub minimum_ordinal:u64,
    pub minimum_epoch:u64,
    pub original_prefix_sha256:[u8;32],
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn hold(reason:&'static str)->Verdict{
    Verdict{documentary_consistent:false,reason,
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
pub fn assess(journal:&Path,checkpoint:&Path,pin:&RetainedPin<'_>)->Verdict{
    let frozen=match fs::read(checkpoint){Ok(v)=>v,Err(_)=>return hold("SIGNED_HIGHWATER_MISSING")};
    if fs::read(checkpoint).ok().as_deref()!=Some(frozen.as_slice()){
        return hold("SIGNED_HIGHWATER_CHANGED");
    }
    if sha256(&frozen)!=pin.exact_signed_bytes_sha256{
        return hold("RETAINED_SIGNED_BYTES_MISMATCH");
    }
    let signed=match SignedHead::decode(&frozen){Ok(v)=>v,Err(e)=>return hold(e)};
    if sha256(pin.signer_sec1)!=pin.signer_key_sha256{
        return hold("SIGNER_KEY_PIN_MISMATCH");
    }
    let key=match VerifyingKey::from_sec1_bytes(pin.signer_sec1){
        Ok(v)=>v,Err(_)=>return hold("INVALID_SIGNER_KEY")
    };
    let signature=match Signature::from_slice(&signed.signature){
        Ok(v)=>v,Err(_)=>return hold("INVALID_HIGHWATER_SIGNATURE")
    };
    if key.verify(&signed.message(),&signature).is_err(){
        return hold("INVALID_HIGHWATER_SIGNATURE");
    }
    if signed.ordinal<pin.minimum_ordinal||signed.epoch<pin.minimum_epoch{
        return hold("RETAINED_HIGHWATER_ROLLBACK");
    }
    if signed.historical_prefix_sha256!=pin.original_prefix_sha256{
        return hold("ORIGINAL_PREFIX_SUBSTITUTION");
    }
    // Missing journal must be denied, even if the empty genesis state
    // would otherwise be accepted by the journal inspection function.
    let before=match fs::read(journal){Ok(v)=>v,Err(_)=>return hold("ORIGINAL_ENROLLMENT_JOURNAL_MISSING")};
    if before.is_empty(){return hold("ORIGINAL_ENROLLMENT_JOURNAL_EMPTY");}
    let state=match durable_witness_enrollment::inspect(journal){
        Ok(v)=>v,Err(_)=>return hold("ENROLLMENT_JOURNAL_CORRUPT_OR_TORN")
    };
    if fs::read(journal).ok().as_deref()!=Some(before.as_slice()){
        return hold("ENROLLMENT_JOURNAL_CHANGED");
    }
    if sha256(&before)!=signed.journal_sha256{
        return hold("ENROLLMENT_SOURCE_BYTES_MISMATCH");
    }
    if state.ordinal!=signed.ordinal||
       state.highwater_epoch!=signed.epoch||state.tip!=signed.tip{
        return hold("ENROLLMENT_HIGHWATER_DIVERGENCE");
    }
    if state.original_prefix_sha256!=Some(signed.historical_prefix_sha256){
        return hold("ENROLLMENT_HISTORICAL_PREFIX_DIVERGENCE");
    }
    if fs::read(checkpoint).ok().as_deref()!=Some(frozen.as_slice()){
        return hold("SIGNED_HIGHWATER_CHANGED");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
