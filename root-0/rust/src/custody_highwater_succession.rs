//! Root 0 — signed external custody highwater succession, read-only.
//! Two P-256 signatures bind the exact predecessor custody-record bytes,
//! original source highwater, and successor identity/epoch. A separately
//! supplied pin is a trust premise, NOT proof of independent administration.
use crate::{
    authenticated_custody_evidence::{self,AuthorityPin},
    retained_enrollment_highwater::RetainedPin,
    sha256,
};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{fs,path::Path};

const DOMAIN:&[u8]=b"ROOT0-CUSTODY-HIGHWATER-SUCCESSION-V1\0";
pub const SIZE:usize=DOMAIN.len()+32*6+8*3+64*2;

#[derive(Clone,Debug)]
pub struct SignedSuccession {
    pub predecessor_id:[u8;32],
    pub successor_id:[u8;32],
    pub successor_control_domain:[u8;32],
    pub predecessor_record_sha256:[u8;32],
    pub original_highwater_sha256:[u8;32],
    pub original_tip:[u8;32],
    pub predecessor_epoch:u64,
    pub successor_epoch:u64,
    pub retained_ordinal:u64,
    pub predecessor_signature:[u8;64],
    pub successor_signature:[u8;64],
}
impl SignedSuccession {
    pub fn message(&self)->Vec<u8>{
        let mut b=DOMAIN.to_vec();
        for v in [self.predecessor_id,self.successor_id,
            self.successor_control_domain,self.predecessor_record_sha256,
            self.original_highwater_sha256,self.original_tip]{
            b.extend_from_slice(&v);
        }
        for n in [self.predecessor_epoch,self.successor_epoch,self.retained_ordinal]{
            b.extend_from_slice(&n.to_be_bytes());
        }
        b
    }
    pub fn encode(&self)->Vec<u8>{
        let mut b=self.message();
        b.extend_from_slice(&self.predecessor_signature);
        b.extend_from_slice(&self.successor_signature);
        b
    }
    pub fn decode(bytes:&[u8])->Result<Self,&'static str>{
        if bytes.len()!=SIZE || !bytes.starts_with(DOMAIN){
            return Err("SUCCESSION_SCHEMA_OR_LENGTH");
        }
        let mut i=DOMAIN.len();
        let field=|offset:&mut usize| {
            let mut v=[0u8;32];v.copy_from_slice(&bytes[*offset..*offset+32]);*offset+=32;v
        };
        let predecessor_id=field(&mut i);
        let successor_id=field(&mut i);
        let successor_control_domain=field(&mut i);
        let predecessor_record_sha256=field(&mut i);
        let original_highwater_sha256=field(&mut i);
        let original_tip=field(&mut i);
        let number=|offset:&mut usize| {
            let n=u64::from_be_bytes(bytes[*offset..*offset+8].try_into().unwrap());
            *offset+=8;n
        };
        let predecessor_epoch=number(&mut i);
        let successor_epoch=number(&mut i);
        let retained_ordinal=number(&mut i);
        let mut predecessor_signature=[0;64];
        predecessor_signature.copy_from_slice(&bytes[i..i+64]);i+=64;
        let mut successor_signature=[0;64];
        successor_signature.copy_from_slice(&bytes[i..i+64]);
        Ok(Self{predecessor_id,successor_id,successor_control_domain,
            predecessor_record_sha256,original_highwater_sha256,original_tip,
            predecessor_epoch,successor_epoch,retained_ordinal,
            predecessor_signature,successor_signature})
    }
}
pub struct SuccessorPin<'a>{
    pub successor_id:[u8;32],
    pub successor_domain:[u8;32],
    pub successor_key:&'a [u8],
    pub successor_key_sha256:[u8;32],
    pub signed_succession_sha256:[u8;32],
    pub retained_minimum_epoch:u64,
    pub retained_minimum_ordinal:u64,
    /// Proof of custody must come from an independently controlled system.
    /// This read-only gate does not elevate any supplied assertion to custody.
}
#[derive(Debug,Clone,PartialEq,Eq)]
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
fn verify(key:&[u8],signature:&[u8;64],message:&[u8])->bool{
    VerifyingKey::from_sec1_bytes(key).ok().is_some_and(|v|
        Signature::from_slice(signature).ok().is_some_and(|s|
            v.verify(message,&s).is_ok()))
}
/// Check an exact frozen successor file against signed predecessor custody
/// and the original retained journal, twice, without granting recovery.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    original_journal:&Path,original_highwater:&Path,
    original_pin:&RetainedPin<'_>,
    authority_a:&Path,pin_a:&AuthorityPin<'_>,
    authority_b:&Path,pin_b:&AuthorityPin<'_>,
    succession_file:&Path,successor_pin:&SuccessorPin<'_>,
)->Verdict{
    let prior=authenticated_custody_evidence::assess(
        original_journal,original_highwater,original_pin,
        authority_a,pin_a,authority_b,pin_b);
    if !prior.documentary_consistent{return hold("PREDECESSOR_CUSTODY_REJECTED");}
    if successor_pin.successor_id==[0;32]||
       successor_pin.successor_id==pin_a.authority_id||
       successor_pin.successor_id==pin_b.authority_id||
       successor_pin.successor_domain==pin_a.control_domain||
       successor_pin.successor_domain==pin_b.control_domain||
       successor_pin.successor_key_sha256==pin_a.public_key_sha256||
       successor_pin.successor_key_sha256==pin_b.public_key_sha256{
        return hold("SUCCESSOR_ID_OR_DOMAIN_COLLISION");
    }
    let frozen=match fs::read(succession_file){
        Ok(b)=>b,Err(_)=>return hold("SUCCESSION_FILE_MISSING")
    };
    if sha256(&frozen)!=successor_pin.signed_succession_sha256{
        return hold("SUCCESSION_PIN_MISMATCH");
    }
    let record=match SignedSuccession::decode(&frozen){
        Ok(r)=>r,Err(e)=>return hold(e)
    };
    if record.successor_id!=successor_pin.successor_id||
       record.successor_control_domain!=successor_pin.successor_domain||
       record.predecessor_id!=pin_a.authority_id{
        return hold("SUCCESSION_IDENTITY_MISMATCH");
    }
    if record.original_highwater_sha256!=original_pin.exact_signed_bytes_sha256{
        return hold("SUCCESSION_ORIGINAL_HEAD_CHANGED");
    }
    let predecessor=match fs::read(authority_a){
        Ok(v)=>v,Err(_)=>return hold("PREDECESSOR_MISSING")
    };
    if sha256(&predecessor)!=record.predecessor_record_sha256||
       record.predecessor_record_sha256!=pin_a.pinned_record_sha256{
        return hold("SUCCESSION_PARENT_CHANGED");
    }
    let parent=match authenticated_custody_evidence::CustodyRecord::decode(&predecessor){
        Ok(v)=>v,Err(_)=>return hold("PREDECESSOR_INVALID")
    };
    if record.predecessor_epoch!=parent.retained_epoch||
       record.original_tip!=parent.retained_tip||
       record.retained_ordinal!=parent.retained_ordinal{
        return hold("SUCCESSION_ANCESTRY_MISMATCH");
    }
    if record.successor_epoch<=record.predecessor_epoch||
       record.successor_epoch<successor_pin.retained_minimum_epoch||
       record.retained_ordinal<successor_pin.retained_minimum_ordinal{
        return hold("SUCCESSION_ROLLBACK");
    }
    if sha256(successor_pin.successor_key)!=successor_pin.successor_key_sha256{
        return hold("SUCCESSOR_KEY_PIN_MISMATCH");
    }
    let message=record.message();
    if !verify(pin_a.public_key_sec1,&record.predecessor_signature,&message){
        return hold("PREDECESSOR_SIGNATURE_INVALID");
    }
    if !verify(successor_pin.successor_key,&record.successor_signature,&message){
        return hold("SUCCESSOR_SIGNATURE_INVALID");
    }
    if fs::read(succession_file).ok().as_deref()!=Some(frozen.as_slice())||
       fs::read(authority_a).ok().as_deref()!=Some(predecessor.as_slice()){
        return hold("SUCCESSION_CHANGED_DURING_READBACK");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
