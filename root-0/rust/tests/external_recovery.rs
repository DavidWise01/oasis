use p256::ecdsa::{signature::Signer,Signature,SigningKey,VerifyingKey};
use root0_crypto::{canonical_bytes,sha256,signature_message,Pins,Receipt,SignedCheckpoint};
use root0_crypto::one_use_highwater::{consume,inspect,GENESIS};
use root0_crypto::external_recovery::{assess,FrozenCheckpoint};
use std::{collections::HashSet,fs,path::PathBuf,sync::atomic::{AtomicU64,Ordering}};
static COUNTER:AtomicU64=AtomicU64::new(1);
struct Case{journal:PathBuf,external:PathBuf,bytes:Vec<u8>,pin:[u8;32]}
impl Drop for Case{
 fn drop(&mut self){let _=fs::remove_file(&self.journal);let _=fs::remove_file(&self.external);}
}
fn case()->Case{
 let n=COUNTER.fetch_add(1,Ordering::Relaxed);
 let root=std::env::temp_dir();
 let journal=root.join(format!("root0-ext-{}-{n}.journal",std::process::id()));
 let external=root.join(format!("root0-ext-{}-{n}.checkpoint",std::process::id()));
 let receipts=vec![Receipt{ordinal:1,source:0,target:1,amount:1,
     before:[-1,0,1],after:[-2,1,1]}];
 let retained=canonical_bytes(&receipts).unwrap();
 let digest=sha256(&retained);
 let signer=SigningKey::from_slice(&[7u8;32]).unwrap();
 let public=VerifyingKey::from(&signer).to_encoded_point(false);
 let public=public.as_bytes().to_vec();
 let challenge=b"external-recovery-1".to_vec();
 let sig:Signature=signer.sign(&signature_message(&digest,2,&challenge).unwrap());
 let signed=SignedCheckpoint{digest,epoch:2,challenge,
     signature:sig.to_bytes().into()};
 let used=HashSet::new();
 let pins=Pins{retained_bytes:&retained,key_sha256:sha256(&public),
     minimum_epoch:1,consumed_challenges:&used};
 let admitted=consume(&journal,&receipts,&signed,&public,&pins,0,GENESIS,0);
 assert!(admitted.consistent,"{}",admitted.reason);
 let bytes=fs::read(&journal).unwrap();
 let s=inspect(&journal).unwrap();
 let checkpoint=FrozenCheckpoint{ordinal:s.ordinal,highwater:s.highwater,
     tip:s.tip,journal_sha256:sha256(&bytes)};
 let frozen=checkpoint.encode();
 let pin=sha256(&frozen);
 fs::write(&external,frozen).unwrap();
 Case{journal,external,bytes,pin}
}
fn deny(c:&Case,needle:&str){
 let v=assess(&c.journal,&c.external,c.pin);
 assert!(!v.documentary_consistent,"{:?}",v);
 assert_eq!(v.reason,needle);
 assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn original_retained_checkpoint_is_documentary_only(){
 let c=case();let v=assess(&c.journal,&c.external,c.pin);
 assert!(v.documentary_consistent,"{:?}",v);
 assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn absent_external_checkpoint_denied(){
 let c=case();fs::remove_file(&c.external).unwrap();
 deny(&c,"EXTERNAL_CHECKPOINT_UNAVAILABLE");
}
#[test]fn missing_original_journal_denied(){
 let c=case();fs::remove_file(&c.journal).unwrap();
 deny(&c,"ORIGINAL_JOURNAL_UNAVAILABLE");
}
#[test]fn stale_exact_checkpoint_pin_denied(){
 let mut c=case();c.pin=[0u8;32];
 deny(&c,"EXTERNAL_CHECKPOINT_PIN_MISMATCH");
}
#[test]fn truncated_journal_denied_without_repair(){
 let c=case();fs::write(&c.journal,&c.bytes[..c.bytes.len()-1]).unwrap();
 deny(&c,"ORIGINAL_JOURNAL_CORRUPT_OR_INTERRUPTED");
}
#[test]fn corrupted_journal_denied_without_repair(){
 let c=case();let mut b=c.bytes.clone();b[31]^=1;fs::write(&c.journal,b).unwrap();
 deny(&c,"ORIGINAL_JOURNAL_CORRUPT_OR_INTERRUPTED");
}
#[test]fn truncated_checkpoint_denied(){
 let mut c=case();let mut b=fs::read(&c.external).unwrap();b.pop();
 c.pin=sha256(&b);fs::write(&c.external,b).unwrap();
 deny(&c,"EXTERNAL_CHECKPOINT_SCHEMA_OR_LENGTH");
}
#[test]fn mismatched_retained_ordinal_denied(){
 let mut c=case();let mut b=fs::read(&c.external).unwrap();
 let offset=b.len()-80;b[offset+7]=2;
 c.pin=sha256(&b);fs::write(&c.external,b).unwrap();
 deny(&c,"RETAINED_ORDINAL_MISMATCH");
}
#[test]fn mismatched_retained_highwater_denied(){
 let mut c=case();let mut b=fs::read(&c.external).unwrap();
 let offset=b.len()-72;b[offset+7]=3;
 c.pin=sha256(&b);fs::write(&c.external,b).unwrap();
 deny(&c,"RETAINED_HIGHWATER_MISMATCH");
}
#[test]fn substituted_retained_tip_denied(){
 let mut c=case();let mut b=fs::read(&c.external).unwrap();
 let offset=b.len()-64;b[offset]^=1;
 c.pin=sha256(&b);fs::write(&c.external,b).unwrap();
 deny(&c,"RETAINED_TIP_MISMATCH");
}
#[test]fn substituted_original_bytes_denied(){
 let c=case();let mut b=c.bytes.clone();b.push(0);
 fs::write(&c.journal,b).unwrap();
 deny(&c,"ORIGINAL_JOURNAL_CORRUPT_OR_INTERRUPTED");
}
#[test]fn empty_original_denied(){
 let c=case();fs::write(&c.journal,b"").unwrap();
 deny(&c,"ORIGINAL_JOURNAL_EMPTY_OR_OVERSIZE");
}
#[test]fn coupled_old_checkpoint_and_old_journal_is_not_independent_custody(){
 let c=case();let v=assess(&c.journal,&c.external,c.pin);
 assert!(v.documentary_consistent);
 assert!(!v.independent_custody&&!v.may_recover);
}
