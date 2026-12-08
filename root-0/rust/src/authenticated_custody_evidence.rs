//! Root 0: authenticated custody-evidence readback and historical highwater.
//!
//! Two independently *enrolled identifiers*, each with a signed enrollment
//! and a signed checkpoint statement. P-256 verifies signatures, but neither
//! key independence nor genuine external custody is established by these files.
//! Read-only and fail-closed: never permit recovery or physical acts.
use crate::{
    durable_witness_enrollment,
    retained_enrollment_highwater::{self, RetainedPin},
    sha256,
};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{fs,path::Path};

const ENROLL_DOMAIN:&[u8]=b"ROOT0-CUSTODY-ENROLLMENT-V1\0";
const HEAD_DOMAIN:&[u8]=b"ROOT0-CUSTODY-CHECKPOINT-V1\0";
pub const MAX_BYTES:usize=4096;
#[derive(Clone,Debug)]
pub struct CustodyRecord {
    pub authority_id:[u8;32],
    pub control_domain:[u8;32],
    pub enrollment_epoch:u64,
    pub retained_ordinal:u64,
    pub retained_epoch:u64,
    pub retained_tip:[u8;32],
    pub historical_head_sha256:[u8;32],
    pub enrollment_signature:[u8;64],
    pub checkpoint_signature:[u8;64],
}
impl CustodyRecord {
    pub fn enrollment_message(&self)->Vec<u8>{
        let mut b=ENROLL_DOMAIN.to_vec();
        b.extend_from_slice(&self.authority_id);
        b.extend_from_slice(&self.control_domain);
        b.extend_from_slice(&self.enrollment_epoch.to_be_bytes());
        b
    }
    pub fn checkpoint_message(&self)->Vec<u8>{
        let mut b=HEAD_DOMAIN.to_vec();
        b.extend_from_slice(&self.authority_id);
        b.extend_from_slice(&self.control_domain);
        b.extend_from_slice(&self.enrollment_epoch.to_be_bytes());
        b.extend_from_slice(&self.retained_ordinal.to_be_bytes());
        b.extend_from_slice(&self.retained_epoch.to_be_bytes());
        b.extend_from_slice(&self.retained_tip);
        b.extend_from_slice(&self.historical_head_sha256);
        b
    }
    pub fn encode(&self)->Vec<u8>{
        let mut b=self.checkpoint_message();
        b.extend_from_slice(&self.enrollment_signature);
        b.extend_from_slice(&self.checkpoint_signature);
        b
    }
    pub fn decode(data:&[u8])->Result<Self,&'static str>{
        let size=HEAD_DOMAIN.len()+32+32+8+8+8+32+32+64+64;
        if data.len()!=size||!data.starts_with(HEAD_DOMAIN){
            return Err("CUSTODY_RECORD_SCHEMA_OR_LENGTH");
        }
        let mut i=HEAD_DOMAIN.len();
        let field=|at:&mut usize|{let mut x=[0u8;32];x.copy_from_slice(&data[*at..*at+32]);*at+=32;x};
        let authority_id=field(&mut i);
        let control_domain=field(&mut i);
        let enrollment_epoch=u64::from_be_bytes(data[i..i+8].try_into().map_err(|_|"CUSTODY_RECORD_LENGTH")?);i+=8;
        let retained_ordinal=u64::from_be_bytes(data[i..i+8].try_into().map_err(|_|"CUSTODY_RECORD_LENGTH")?);i+=8;
        let retained_epoch=u64::from_be_bytes(data[i..i+8].try_into().map_err(|_|"CUSTODY_RECORD_LENGTH")?);i+=8;
        let retained_tip=field(&mut i);
        let historical_head_sha256=field(&mut i);
        let mut enrollment_signature=[0;64];enrollment_signature.copy_from_slice(&data[i..i+64]);i+=64;
        let mut checkpoint_signature=[0;64];checkpoint_signature.copy_from_slice(&data[i..i+64]);
        Ok(Self{authority_id,control_domain,enrollment_epoch,retained_ordinal,
            retained_epoch,retained_tip,historical_head_sha256,
            enrollment_signature,checkpoint_signature})
    }
}
pub struct AuthorityPin<'a>{
    pub authority_id:[u8;32],
    pub control_domain:[u8;32],
    pub public_key_sec1:&'a [u8],
    pub public_key_sha256:[u8;32],
    pub pinned_record_sha256:[u8;32],
    pub retained_minimum_epoch:u64,
    pub retained_minimum_ordinal:u64,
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
    Verdict{documentary_consistent:false,reason,independent_custody:false,
        may_recover:false,physical_act_allowed:false}
}
fn verify_signature(key:&VerifyingKey,signature:&[u8;64],message:&[u8])->bool{
    Signature::from_slice(signature).is_ok_and(|s|key.verify(message,&s).is_ok())
}
fn acquire(file:&Path,pin:&AuthorityPin<'_>)->Result<CustodyRecord,&'static str>{
    let first=fs::read(file).map_err(|_|"CUSTODY_RECORD_MISSING")?;
    if first.len()>MAX_BYTES{return Err("CUSTODY_RECORD_OVERSIZE");}
    if fs::read(file).ok().as_deref()!=Some(first.as_slice()){
        return Err("CUSTODY_RECORD_CHANGED");
    }
    if sha256(&first)!=pin.pinned_record_sha256{
        return Err("CUSTODY_RECORD_PIN_MISMATCH");
    }
    let r=CustodyRecord::decode(&first)?;
    if r.authority_id==[0;32]||r.control_domain==[0;32]||
       r.authority_id!=pin.authority_id||r.control_domain!=pin.control_domain{
        return Err("CUSTODY_IDENTITY_MISMATCH");
    }
    if sha256(pin.public_key_sec1)!=pin.public_key_sha256{
        return Err("CUSTODY_KEY_PIN_MISMATCH");
    }
    let key=VerifyingKey::from_sec1_bytes(pin.public_key_sec1)
        .map_err(|_|"CUSTODY_PUBLIC_KEY_INVALID")?;
    if !verify_signature(&key,&r.enrollment_signature,&r.enrollment_message()){
        return Err("CUSTODY_ENROLLMENT_SIGNATURE_INVALID");
    }
    if !verify_signature(&key,&r.checkpoint_signature,&r.checkpoint_message()){
        return Err("CUSTODY_CHECKPOINT_SIGNATURE_INVALID");
    }
    if r.retained_epoch<r.enrollment_epoch||
       r.retained_epoch<pin.retained_minimum_epoch||
       r.retained_ordinal<pin.retained_minimum_ordinal{
        return Err("CUSTODY_RETAINED_ROLLBACK");
    }
    Ok(r)
}
/// Acquires two independently pinned signed records and reconciles them
/// with original signed highwater and original enrollment journal.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    original_journal:&Path,original_highwater:&Path,
    original_pin:&RetainedPin<'_>,
    record_a:&Path,pin_a:&AuthorityPin<'_>,
    record_b:&Path,pin_b:&AuthorityPin<'_>,
)->Verdict{
    if pin_a.authority_id==pin_b.authority_id||
       pin_a.control_domain==pin_b.control_domain||
       pin_a.public_key_sha256==pin_b.public_key_sha256||
       record_a==record_b{
        return hold("CUSTODY_AUTHORITIES_NOT_SEPARATE");
    }
    let a=match acquire(record_a,pin_a){Ok(v)=>v,Err(e)=>return hold(e)};
    let b=match acquire(record_b,pin_b){Ok(v)=>v,Err(e)=>return hold(e)};
    if a.retained_epoch!=b.retained_epoch||a.retained_ordinal!=b.retained_ordinal||
       a.retained_tip!=b.retained_tip||
       a.historical_head_sha256!=b.historical_head_sha256{
        return hold("COMPETING_CUSTODY_HISTORIES");
    }
    let original=retained_enrollment_highwater::assess(
        original_journal,original_highwater,original_pin);
    if !original.documentary_consistent{return hold("ORIGINAL_HIGHWATER_REJECTED");}
    if a.historical_head_sha256!=original_pin.exact_signed_bytes_sha256{
        return hold("CUSTODY_ORIGINAL_HEAD_MISMATCH");
    }
    let state=match durable_witness_enrollment::inspect(original_journal){
        Ok(v)=>v,Err(_)=>return hold("ORIGINAL_HISTORY_INVALID"),
    };
    if state.ordinal!=a.retained_ordinal||state.highwater_epoch!=a.retained_epoch||
       state.tip!=a.retained_tip{
        return hold("CUSTODY_ORIGINAL_ANCESTRY_MISMATCH");
    }
    // Detect mutations during review; two reads are not independent transport.
    if fs::read(record_a).ok().as_deref().is_none_or(|v|sha256(v)!=pin_a.pinned_record_sha256)||
       fs::read(record_b).ok().as_deref().is_none_or(|v|sha256(v)!=pin_b.pinned_record_sha256){
        return hold("CUSTODY_EVIDENCE_CHANGED_DURING_REVIEW");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
