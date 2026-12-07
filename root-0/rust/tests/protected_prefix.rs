include!("signed_successor_highwater.rs");
use root0_crypto::protected_prefix::{self as prefix,WitnessChallenge,Trust};

struct ProtectedCase{
    highwater:HighwaterCase,
    ledger:PathBuf,
    retained_prefix:Vec<u8>,
    signer_key:Vec<u8>,
    challenge:WitnessChallenge,
}
impl Drop for ProtectedCase{
    fn drop(&mut self){let _=fs::remove_file(&self.ledger);}
}
fn resign_witness(c:&mut ProtectedCase){
    let signer=SigningKey::from_slice(&[17u8;32]).unwrap();
    let message=c.challenge.message().unwrap();
    let signature:Signature=signer.sign(&message);
    c.challenge.signature=signature.to_bytes().into();
}
fn protected_case()->ProtectedCase{
    let highwater=highwater_case();
    let retained_prefix=fs::read(&highwater.journal).unwrap();
    let signer=SigningKey::from_slice(&[17u8;32]).unwrap();
    let signer_key=VerifyingKey::from(&signer).to_encoded_point(false)
        .as_bytes().to_vec();
    let ledger=highwater.journal.with_extension("protected.witness");
    let challenge=WitnessChallenge{
        witness_id:[17;32],ordinal:highwater.signed.ordinal,
        epoch:highwater.signed.epoch,
        retained_prefix_sha256:sha256(&retained_prefix),
        retained_checkpoint_sha256:highwater.pinned_bytes,
        nonce:b"protected-prefix-challenge-001".to_vec(),
        signature:[0;64],
    };
    let mut c=ProtectedCase{highwater,ledger,retained_prefix,signer_key,challenge};
    resign_witness(&mut c);c
}
impl ProtectedCase{
    fn consume(&self,ordinal:u64,tip:[u8;32])->prefix::Verdict{
        let retained=RetainedPin{
            exact_checkpoint_sha256:self.highwater.pinned_bytes,
            signer_sec1:&self.highwater.signer_key,
            signer_key_sha256:sha256(&self.highwater.signer_key),
            minimum_ordinal:self.highwater.min_ordinal,
            minimum_epoch:self.highwater.min_epoch,
            expected_original_checkpoint_sha256:
                self.highwater.origin.signed.original_checkpoint_sha256,
        };
        let trust=Trust{
            retained_prefix:&self.retained_prefix,
            retained_prefix_sha256:sha256(&self.retained_prefix),
            witness_key:&self.signer_key,
            witness_key_sha256:sha256(&self.signer_key),
            enrolled_witness_id:[17;32],
            retained_ordinal:self.highwater.signed.ordinal,
            retained_tip:self.highwater.signed.tip,
            minimum_epoch:self.highwater.min_epoch,
        };
        prefix::consume(&self.ledger,&self.highwater.journal,
            &self.highwater.checkpoint,&retained,&self.challenge,
            &trust,tip,ordinal)
    }
}
fn reject(c:&ProtectedCase,ordinal:u64,tip:[u8;32],reason:&str){
    let verdict=c.consume(ordinal,tip);
    assert_eq!(verdict.reason,reason,"{:?}",verdict);
    assert!(!verdict.documentary_consistent&&!verdict.independent_custody);
    assert!(!verdict.may_recover&&!verdict.physical_act_allowed);
}
#[test]fn protected_prefix_witness_first_receipt_documentary_only(){
    let c=protected_case();let v=c.consume(0,prefix::GENESIS);
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
    assert_eq!(prefix::inspect(&c.ledger).unwrap().ordinal,1);
}
#[test]fn cross_session_reused_witness_challenge_denied(){
    let c=protected_case();assert!(c.consume(0,prefix::GENESIS).documentary_consistent);
    let s=prefix::inspect(&c.ledger).unwrap();
    reject(&c,1,s.tip,"WITNESS_CHALLENGE_REPLAY");
}
#[test]fn stale_witness_tip_denied(){
    let c=protected_case();assert!(c.consume(0,prefix::GENESIS).documentary_consistent);
    reject(&c,0,prefix::GENESIS,"WITNESS_RETAINED_TIP_MISMATCH");
}
#[test]fn protected_prefix_forged_witness_signature_denied(){
    let mut c=protected_case();c.challenge.signature=[0;64];
    reject(&c,0,prefix::GENESIS,"INVALID_WITNESS_SIGNATURE");
    assert!(!c.ledger.exists());
}
#[test]fn missing_successor_journal_denied(){
    let c=protected_case();fs::remove_file(&c.highwater.journal).unwrap();
    reject(&c,0,prefix::GENESIS,"SUCCESSOR_SOURCE_MISSING");
}
#[test]fn historic_prefix_byte_substitution_denied(){
    let c=protected_case();let mut bytes=c.retained_prefix.clone();bytes[0]^=1;
    fs::write(&c.highwater.journal,bytes).unwrap();
    reject(&c,0,prefix::GENESIS,"HISTORICAL_PREFIX_CHANGED");
}
#[test]fn highwater_signature_forgery_denied(){
    let c=protected_case();let mut bytes=fs::read(&c.highwater.checkpoint).unwrap();
    let last=bytes.len()-1;bytes[last]^=1;fs::write(&c.highwater.checkpoint,bytes).unwrap();
    reject(&c,0,prefix::GENESIS,"SIGNED_HIGHWATER_REJECTED");
}
#[test]fn witness_wrong_retained_epoch_denied(){
    let mut c=protected_case();c.challenge.epoch=1;resign_witness(&mut c);
    reject(&c,0,prefix::GENESIS,"WITNESS_EPOCH_ROLLBACK");
}
#[test]fn competing_witness_checkpoint_digest_denied(){
    let mut c=protected_case();c.challenge.retained_checkpoint_sha256=[9;32];
    resign_witness(&mut c);
    reject(&c,0,prefix::GENESIS,"WITNESS_CHECKPOINT_ID_MISMATCH");
}
#[test]fn torn_witness_receipt_denied(){
    let c=protected_case();assert!(c.consume(0,prefix::GENESIS).documentary_consistent);
    let mut bytes=fs::read(&c.ledger).unwrap();bytes.pop();
    fs::write(&c.ledger,bytes).unwrap();
    assert_eq!(prefix::inspect(&c.ledger).unwrap_err(),"TORN_WITNESS_RECEIPT");
    reject(&c,0,prefix::GENESIS,"TORN_WITNESS_RECEIPT");
}
#[test]fn corrupted_witness_hash_denied(){
    let c=protected_case();assert!(c.consume(0,prefix::GENESIS).documentary_consistent);
    let mut bytes=fs::read(&c.ledger).unwrap();
    let last=bytes.len()-20;bytes[last]^=1;
    fs::write(&c.ledger,bytes).unwrap();
    assert_eq!(prefix::inspect(&c.ledger).unwrap_err(),"WITNESS_LEDGER_HASH_CORRUPT");
}
#[test]fn competing_writer_lock_denied(){
    let c=protected_case();let lock=c.ledger.with_extension("witness.lock");
    fs::write(&lock,b"owned").unwrap();
    reject(&c,0,prefix::GENESIS,"WITNESS_LOCK_BUSY");
    assert!(lock.exists());fs::remove_file(lock).unwrap();
}
