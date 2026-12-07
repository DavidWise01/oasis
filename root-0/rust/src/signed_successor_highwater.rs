//! Root 0 — signed successor highwater cross-run documentary readback.
//! Read-only; pinned exact checkpoint bytes and P-256 public key must
//! be acquired from trustworthy external sources. No custody is inferred.
use crate::{sha256,successor_consumption};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{fs,path::Path};
const DOMAIN:&[u8]=b"ROOT0-SIGNED-SUCCESSOR-HIGHWATER-V1\0";
const MAX_BYTES:usize=1_048_576;
pub const CHECKPOINT_SIZE:usize=DOMAIN.len()+8+8+32+32+8+8+32+32+64;
#[derive(Clone,Debug)]
pub struct SignedHighwater{
    pub ordinal:u64,
    pub epoch:u64,
    pub tip:[u8;32],
    pub journal_sha256:[u8;32],
    pub original_ordinal:u64,
    pub original_highwater:u64,
    pub original_tip:[u8;32],
    pub original_checkpoint_sha256:[u8;32],
    pub signature:[u8;64],
}
impl SignedHighwater{
    pub fn message(&self)->Vec<u8>{
        let mut b=Vec::with_capacity(CHECKPOINT_SIZE-64);
        b.extend_from_slice(DOMAIN);
        b.extend_from_slice(&self.ordinal.to_be_bytes());
        b.extend_from_slice(&self.epoch.to_be_bytes());
        b.extend_from_slice(&self.tip);
        b.extend_from_slice(&self.journal_sha256);
        b.extend_from_slice(&self.original_ordinal.to_be_bytes());
        b.extend_from_slice(&self.original_highwater.to_be_bytes());
        b.extend_from_slice(&self.original_tip);
        b.extend_from_slice(&self.original_checkpoint_sha256);
        b
    }
    pub fn encode(&self)->Vec<u8>{
        let mut b=self.message();b.extend_from_slice(&self.signature);b
    }
    pub fn decode(b:&[u8])->Result<Self,&'static str>{
        if b.len()!=CHECKPOINT_SIZE||!b.starts_with(DOMAIN){
            return Err("SIGNED_HIGHWATER_SCHEMA_OR_LENGTH");
        }
        let mut i=DOMAIN.len();
        let ordinal=u64::from_be_bytes(b[i..i+8].try_into().map_err(|_|"TRUNCATED_ORDINAL")?);i+=8;
        let epoch=u64::from_be_bytes(b[i..i+8].try_into().map_err(|_|"TRUNCATED_EPOCH")?);i+=8;
        let mut tip=[0;32];tip.copy_from_slice(&b[i..i+32]);i+=32;
        let mut journal_sha256=[0;32];journal_sha256.copy_from_slice(&b[i..i+32]);i+=32;
        let original_ordinal=u64::from_be_bytes(b[i..i+8].try_into().map_err(|_|"TRUNCATED_ORIGINAL_ORDINAL")?);i+=8;
        let original_highwater=u64::from_be_bytes(b[i..i+8].try_into().map_err(|_|"TRUNCATED_ORIGINAL_HIGHWATER")?);i+=8;
        let mut original_tip=[0;32];original_tip.copy_from_slice(&b[i..i+32]);i+=32;
        let mut original_checkpoint_sha256=[0;32];original_checkpoint_sha256.copy_from_slice(&b[i..i+32]);i+=32;
        let mut signature=[0;64];signature.copy_from_slice(&b[i..i+64]);
        Ok(Self{ordinal,epoch,tip,journal_sha256,original_ordinal,
            original_highwater,original_tip,original_checkpoint_sha256,signature})
    }
}
pub struct RetainedPin<'a>{
    pub exact_checkpoint_sha256:[u8;32],
    pub signer_sec1:&'a [u8],
    pub signer_key_sha256:[u8;32],
    pub minimum_ordinal:u64,
    pub minimum_epoch:u64,
    pub expected_original_checkpoint_sha256:[u8;32],
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn deny(reason:&'static str)->Verdict{
    Verdict{documentary_consistent:false,reason,independent_custody:false,
        may_recover:false,physical_act_allowed:false}
}
/// Two reads of one local file detect some changes but are NOT independent
/// acquisition. The separately supplied pin and enrollment are trust inputs.
pub fn assess(journal:&Path,checkpoint:&Path,pin:&RetainedPin<'_>)->Verdict{
    let frozen=match fs::read(checkpoint){Ok(b)=>b,Err(_)=>return deny("SIGNED_CHECKPOINT_MISSING")};
    let second=match fs::read(checkpoint){Ok(b)=>b,Err(_)=>return deny("SIGNED_CHECKPOINT_MISSING")};
    if frozen!=second{return deny("SIGNED_CHECKPOINT_CHANGED");}
    if sha256(&frozen)!=pin.exact_checkpoint_sha256{
        return deny("SIGNED_CHECKPOINT_PIN_MISMATCH");
    }
    let signed=match SignedHighwater::decode(&frozen){
        Ok(s)=>s,Err(e)=>return deny(e)
    };
    if sha256(pin.signer_sec1)!=pin.signer_key_sha256{
        return deny("SIGNER_KEY_PIN_MISMATCH");
    }
    let key=match VerifyingKey::from_sec1_bytes(pin.signer_sec1){
        Ok(k)=>k,Err(_)=>return deny("INVALID_SIGNER_KEY"),
    };
    let signature=match Signature::from_slice(&signed.signature){
        Ok(s)=>s,Err(_)=>return deny("INVALID_HIGHWATER_SIGNATURE"),
    };
    if key.verify(&signed.message(),&signature).is_err(){
        return deny("INVALID_HIGHWATER_SIGNATURE");
    }
    if signed.ordinal<pin.minimum_ordinal||signed.epoch<pin.minimum_epoch{
        return deny("SIGNED_HIGHWATER_ROLLBACK");
    }
    if signed.original_checkpoint_sha256!=pin.expected_original_checkpoint_sha256{
        return deny("ORIGINAL_CHECKPOINT_SUBSTITUTION");
    }
    let before=match fs::read(journal){Ok(b)=>b,Err(_)=>return deny("SUCCESSOR_JOURNAL_MISSING")};
    if before.is_empty()||before.len()>MAX_BYTES{
        return deny("SUCCESSOR_JOURNAL_EMPTY_OR_OVERSIZE");
    }
    let state=match successor_consumption::inspect(journal){
        Ok(v)=>v,Err(_)=>return deny("SUCCESSOR_HISTORY_CORRUPT_OR_TORN"),
    };
    let after=match fs::read(journal){Ok(b)=>b,Err(_)=>return deny("SUCCESSOR_JOURNAL_MISSING")};
    if before!=after{return deny("SUCCESSOR_JOURNAL_CHANGED");}
    if sha256(&before)!=signed.journal_sha256{
        return deny("SUCCESSOR_JOURNAL_BYTES_MISMATCH");
    }
    if state.ordinal!=signed.ordinal||state.highwater_epoch!=signed.epoch||
       state.tip!=signed.tip{
        return deny("SUCCESSOR_HIGHWATER_MISMATCH");
    }
    if state.original_commitment!=Some((signed.original_checkpoint_sha256,
        signed.original_ordinal,signed.original_highwater,signed.original_tip)){
        return deny("ORIGINAL_ANCESTRY_MISMATCH");
    }
    // Recheck readback and frozen pin after all processing.
    if fs::read(journal).ok().as_deref()!=Some(before.as_slice())||
       fs::read(checkpoint).ok().as_deref()!=Some(frozen.as_slice()){
        return deny("CROSS_RUN_READBACK_CHANGED");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
