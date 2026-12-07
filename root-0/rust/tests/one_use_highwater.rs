use p256::ecdsa::{signature::Signer, Signature, SigningKey, VerifyingKey};
use root0_crypto::{canonical_bytes, sha256, signature_message, Pins, Receipt, SignedCheckpoint};
use root0_crypto::one_use_highwater::{consume, inspect, journal_bytes, GENESIS};
use std::{collections::HashSet,fs,path::PathBuf,sync::atomic::{AtomicU64,Ordering}};
static NEXT: AtomicU64=AtomicU64::new(1);
struct Fixture{
    path:PathBuf,records:Vec<Receipt>,checkpoint:SignedCheckpoint,
    key:Vec<u8>,retained:Vec<u8>,used:HashSet<Vec<u8>>,
}
impl Fixture {
    fn new()->Self{
        let path=std::env::temp_dir().join(format!(
            "root0-{}-{}.bin",std::process::id(),NEXT.fetch_add(1,Ordering::Relaxed)));
        let records=vec![Receipt{ordinal:1,source:0,target:1,amount:1,
            before:[-1,0,1],after:[-2,1,1]}];
        let retained=canonical_bytes(&records).unwrap();
        let digest=sha256(&retained);
        let signing=SigningKey::from_slice(&[7u8;32]).unwrap();
        let key=VerifyingKey::from(&signing).to_encoded_point(false).as_bytes().to_vec();
        let challenge=b"root0-consume-1".to_vec();
        let msg=signature_message(&digest,2,&challenge).unwrap();
        let sig:Signature=signing.sign(&msg);
        let checkpoint=SignedCheckpoint{digest,epoch:2,challenge,signature:sig.to_bytes().into()};
        Self{path,records,checkpoint,key,retained,used:HashSet::new()}
    }
    fn consume(&self,tip:[u8;32],ordinal:u64,floor:u64)->root0_crypto::Verdict{
        consume(&self.path,&self.records,&self.checkpoint,&self.key,
            &Pins{retained_bytes:&self.retained,key_sha256:sha256(&self.key),
            minimum_epoch:1,consumed_challenges:&self.used},
            ordinal,tip,floor)
    }
}
impl Drop for Fixture{
    fn drop(&mut self){
        let _=fs::remove_file(&self.path);
        let _=fs::remove_file(self.path.with_extension("root0.lock"));
    }
}
#[test]fn first_consumption_and_hold(){
    let f=Fixture::new();let v=f.consume(GENESIS,0,0);
    assert!(v.consistent,"{}",v.reason);
    assert!(!v.independent_custody&&!v.physical_act_allowed);
    let s=inspect(&f.path).unwrap();
    assert_eq!(s.ordinal,1);assert_eq!(s.highwater,2);
    assert!(s.consumed.contains(&f.checkpoint.challenge));
}
#[test]fn repeated_challenge_denied_across_reads(){
    let f=Fixture::new();assert!(f.consume(GENESIS,0,0).consistent);
    let s=inspect(&f.path).unwrap();
    assert_eq!(f.consume(s.tip,s.ordinal,2).reason,"PERSISTENT_CHALLENGE_REPLAY");
}
#[test]fn stale_caller_tip_denied(){
    let f=Fixture::new();assert!(f.consume(GENESIS,0,0).consistent);
    assert_eq!(f.consume(GENESIS,0,0).reason,"RETAINED_TIP_MISMATCH");
}
#[test]fn stale_retained_floor_denied(){
    let f=Fixture::new();
    assert_eq!(f.consume(GENESIS,0,1).reason,"JOURNAL_BELOW_RETAINED_FLOOR");
}
#[test]fn stale_proposed_epoch_denied(){
    let f=Fixture::new();
    let mut updated=f.checkpoint.clone();updated.epoch=1;
    assert!(!consume(&f.path,&f.records,&updated,&f.key,
        &Pins{retained_bytes:&f.retained,key_sha256:sha256(&f.key),
            minimum_epoch:0,consumed_challenges:&f.used},
        0,GENESIS,2).consistent);
}
#[test]fn crash_truncated_tail_denied_without_repair(){
    let f=Fixture::new();assert!(f.consume(GENESIS,0,0).consistent);
    let old=journal_bytes(&f.path).unwrap();
    fs::write(&f.path,&old[..old.len()-3]).unwrap();
    assert_eq!(inspect(&f.path).unwrap_err(),"TORN_JOURNAL_TAIL");
    assert_eq!(f.consume(GENESIS,0,0).reason,"TORN_JOURNAL_TAIL");
}
#[test]fn hash_corruption_denied(){
    let f=Fixture::new();assert!(f.consume(GENESIS,0,0).consistent);
    let mut data=journal_bytes(&f.path).unwrap();data[24]^=1;
    fs::write(&f.path,data).unwrap();
    assert!(inspect(&f.path).is_err());
}
#[test]fn missing_magic_denied(){
    let f=Fixture::new();fs::write(&f.path,b"imposter").unwrap();
    assert_eq!(inspect(&f.path).unwrap_err(),"JOURNAL_MAGIC_MISMATCH");
}
#[test]fn writer_conflict_denied_without_touching_lock(){
    let f=Fixture::new();let p=f.path.with_extension("root0.lock");
    fs::write(&p,b"owned").unwrap();
    assert_eq!(f.consume(GENESIS,0,0).reason,"WRITER_LOCK_UNAVAILABLE");
    assert!(p.exists());
}
#[test]fn signed_digest_tamper_denied_no_write(){
    let mut f=Fixture::new();f.checkpoint.digest[0]^=1;
    assert_eq!(f.consume(GENESIS,0,0).reason,"DIGEST_MISMATCH");
    assert!(!f.path.exists());
}
#[test]fn signature_forgery_denied_no_write(){
    let mut f=Fixture::new();f.checkpoint.signature=[0;64];
    assert_eq!(f.consume(GENESIS,0,0).reason,"INVALID_SIGNATURE");
    assert!(!f.path.exists());
}
#[test]fn retained_source_tamper_denied(){
    let mut f=Fixture::new();f.retained.push(0);
    assert_eq!(f.consume(GENESIS,0,0).reason,"RETAINED_BYTES_MISMATCH");
}
#[test]fn repeated_external_nonce_denied(){
    let mut f=Fixture::new();f.used.insert(f.checkpoint.challenge.clone());
    assert_eq!(f.consume(GENESIS,0,0).reason,"CHALLENGE_REPLAY");
}
#[test]fn missing_journal_is_empty_genesis(){
    let f=Fixture::new();let s=inspect(&f.path).unwrap();
    assert_eq!(s.ordinal,0);assert_eq!(s.tip,GENESIS);
}
